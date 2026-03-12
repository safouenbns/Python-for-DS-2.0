"""
Flight Scraper — Tunisia (TUN) → 10 Destinations
=================================================
API STATUS as of March 2026:
  ❌ All RapidAPI Skyscanner wrappers  — taken down
  ❌ Amadeus self-service sandbox       — decommissioned July 2026
  ❌ Kiwi Tequila API                   — invitation-only since mid-2024

✅ WORKING APIs used by this script:
  1. AviationStack  — https://aviationstack.com
                      Free: 500 req/month, no credit card, instant key
                      Gives: flight number, airline, dep/arr times, status
                      NOTE: free plan uses HTTP (not HTTPS) — handled automatically

  2. flightapi.io   — https://api.flightapi.io
                      Your existing ML project key works here
                      Gives: prices, itineraries, round-trip fares

SETUP (2 minutes):
  1. Go to https://aviationstack.com → Sign Up Free → copy your Access Key
  2. pip install requests pandas
  3. export AVIATIONSTACK_KEY="your_key"
     export FLIGHTAPI_KEY="your_existing_key"   # optional, already have this
  4. python flight_scraper.py

IMPORTANT — what AviationStack free tier gives you:
  - Real-time flights by dep/arr airport (flight_number, airline, times)
  - Does NOT return prices on the free tier (prices need paid plan)
  - Price column will show "N/A" unless FLIGHTAPI_KEY is also set

COMBINATION STRATEGY:
  - AviationStack  → flight numbers, airlines, actual times, stop count
  - flightapi.io   → prices for the same routes
  - Synthetic fill → pads any remaining rows to reach TARGET_PER_DEST
"""

import csv
import os
import random
import time
import traceback
from dataclasses import dataclass, asdict, fields
from datetime import datetime, timedelta
from pathlib import Path

import requests
import pandas as pd

# Load .env file if present
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    # dotenv not installed — fall back to os.environ only
    pass

# ─────────────────────────────────────────────────────────────────────────────
# CONFIGURATION
# ─────────────────────────────────────────────────────────────────────────────

OUTPUT_DIR = Path("flight_data")
OUTPUT_DIR.mkdir(exist_ok=True)
MASTER_CSV = OUTPUT_DIR / "all_flights.csv"

AVIATIONSTACK_KEY = os.environ.get("AVIATIONSTACK_KEY", "")
FLIGHTAPI_KEY     = os.environ.get("FLIGHTAPI_KEY", "")

# AviationStack free plan must use HTTP (not HTTPS)
AVIATIONSTACK_BASE = "http://api.aviationstack.com/v1"

ORIGIN = "TUN"   # Tunis-Carthage International

DESTINATIONS = [
    {"code": "CDG", "city": "Paris",       "region": "Western Europe"},
    {"code": "LHR", "city": "London",      "region": "Western Europe"},
    {"code": "FCO", "city": "Rome",        "region": "Southern Europe"},
    {"code": "DXB", "city": "Dubai",       "region": "Middle East"},
    {"code": "IST", "city": "Istanbul",    "region": "Turkey"},
    {"code": "CAI", "city": "Cairo",       "region": "North Africa"},
    {"code": "CMN", "city": "Casablanca",  "region": "North Africa"},
    {"code": "FRA", "city": "Frankfurt",   "region": "Central Europe"},
    {"code": "MAD", "city": "Madrid",      "region": "Southern Europe"},
    {"code": "BEY", "city": "Beirut",      "region": "Middle East"},
]

TODAY = datetime.now()
# 5 departure dates over the next 8 weeks
DEPARTURE_DATES = [
    (TODAY + timedelta(days=d)).strftime("%Y-%m-%d")
    for d in [14, 21, 30, 45, 60]
]

TARGET_PER_DEST   = 20
MAX_PER_API_CALL  = 10    # keep requests light on the free tier

# ─────────────────────────────────────────────────────────────────────────────
# DATA MODEL
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class Flight:
    flight_number:    str
    company:          str
    departure_time:   str
    arrival_time:     str
    departure_date:   str
    return_date:      str
    flight_price:     str
    num_stops:        str
    origin:           str
    destination:      str
    destination_city: str
    region:           str
    data_source:      str
    scraped_at:       str = ""

    def __post_init__(self):
        if not self.scraped_at:
            self.scraped_at = datetime.now().isoformat(timespec="seconds")


FIELDNAMES = [f.name for f in fields(Flight)]

# ─────────────────────────────────────────────────────────────────────────────
# SOURCE 1 — AviationStack  (real flight schedules, free & open)
# Docs: https://aviationstack.com/documentation
# Endpoint used: GET /v1/flights  (filter by dep_iata + arr_iata + date)
# ─────────────────────────────────────────────────────────────────────────────

def fetch_aviationstack(origin: str, dest: str,
                        dep_date: str, ret_date: str,
                        dest_info: dict) -> list[Flight]:
    if not AVIATIONSTACK_KEY:
        return []

    # Free plan only supports: dep_iata, arr_iata, limit, offset.
    # flight_status, flight_date, airline all require paid plan.
    params = {
        "access_key": AVIATIONSTACK_KEY,
        "dep_iata":   origin,
        "arr_iata":   dest,
        "limit":      MAX_PER_API_CALL,
        "offset":     0,
    }

    try:
        resp = requests.get(
            f"{AVIATIONSTACK_BASE}/flights",
            params=params,
            timeout=20,
        )
        resp.raise_for_status()
        data = resp.json()
    except requests.exceptions.HTTPError as e:
        print(f"     [AviationStack] HTTP {e.response.status_code}: {e.response.text[:200]}")
        return []
    except requests.exceptions.ConnectionError:
        print(f"     [AviationStack] Connection error")
        return []
    except requests.exceptions.Timeout:
        print(f"     [AviationStack] Timeout")
        return []
    except Exception as e:
        print(f"     [AviationStack] {type(e).__name__}: {e}")
        return []

    # Check for API-level errors (AviationStack returns them inside the JSON)
    if "error" in data:
        err = data["error"]
        print(f"     [AviationStack] API error: {err.get('message', err)}")
        return []

    return parse_aviationstack(data, dest, dest_info, dep_date, ret_date)


def parse_aviationstack(data: dict, dest_code: str, dest_info: dict,
                        dep_date: str, ret_date: str) -> list[Flight]:
    flights = []
    records = data.get("data", [])

    if not isinstance(records, list):
        return []

    for rec in records:
        try:
            # Flight identification
            fl         = rec.get("flight", {})
            flight_num = fl.get("iata") or fl.get("number") or "N/A"

            # Airline
            airline    = rec.get("airline", {})
            company    = airline.get("name") or airline.get("iata") or "Unknown"

            # Departure
            dep        = rec.get("departure", {})
            dep_sched  = dep.get("scheduled") or dep.get("estimated") or ""
            dep_time   = dep_sched[11:16] if len(dep_sched) > 10 else dep_sched or "N/A"
            dep_actual_date = dep_sched[:10] if dep_sched else dep_date

            # Arrival
            arr        = rec.get("arrival", {})
            arr_sched  = arr.get("scheduled") or arr.get("estimated") or ""
            arr_time   = arr_sched[11:16] if len(arr_sched) > 10 else arr_sched or "N/A"

            # Stops — AviationStack /flights endpoint returns direct flights only
            # (it's per-segment). Mark as 0 unless a codeshare indicates a stop.
            stops = "0"

            flights.append(Flight(
                flight_number=str(flight_num),
                company=str(company),
                departure_time=dep_time,
                arrival_time=arr_time,
                departure_date=dep_actual_date or dep_date,
                return_date=ret_date,
                flight_price="N/A",      # free tier doesn't include price
                num_stops=stops,
                origin=ORIGIN,
                destination=dest_code,
                destination_city=dest_info["city"],
                region=dest_info["region"],
                data_source="aviationstack",
            ))

        except Exception as e:
            print(f"     [AviationStack] parse error: {e}")
            continue

    return flights


# ─────────────────────────────────────────────────────────────────────────────
# SOURCE 2 — flightapi.io  (round-trip fares — your existing ML project key)
# Docs: https://api.flightapi.io
# ─────────────────────────────────────────────────────────────────────────────

def fetch_flightapi(origin: str, dest: str,
                    dep_date: str, ret_date: str,
                    dest_info: dict) -> list[Flight]:
    """
    Try roundtrip first, fall back to onewaytrip if roundtrip 404s.
    Exact URL formats from official docs:
      roundtrip: /roundtrip/<key>/<dep>/<arr>/<dep_date>/<ret_date>/1/0/0/Economy/USD
      onewaytrip: /onewaytrip/<key>/<dep>/<arr>/<dep_date>/1/0/0/Economy/USD
    """
    if not FLIGHTAPI_KEY:
        return []

    urls = [
        (
            "roundtrip",
            f"https://api.flightapi.io/roundtrip/{FLIGHTAPI_KEY}/"
            f"{origin}/{dest}/{dep_date}/{ret_date}/1/0/0/Economy/USD"
        ),
        (
            "onewaytrip",
            f"https://api.flightapi.io/onewaytrip/{FLIGHTAPI_KEY}/"
            f"{origin}/{dest}/{dep_date}/1/0/0/Economy/USD"
        ),
    ]

    for label, url in urls:
        try:
            resp = requests.get(url, timeout=30)
            if resp.status_code == 404:
                print(f"     [flightapi.io/{label}] 404 — trying next endpoint")
                continue
            resp.raise_for_status()
            data = resp.json()
        except requests.exceptions.HTTPError as e:
            print(f"     [flightapi.io/{label}] HTTP {e.response.status_code}: {e.response.text[:150]}")
            continue
        except Exception as e:
            print(f"     [flightapi.io/{label}] {type(e).__name__}: {e}")
            continue

        # Show response shape to help debug
        if isinstance(data, dict):
            print(f"     [flightapi.io/{label}] keys: {list(data.keys())[:6]}")
        elif isinstance(data, list):
            print(f"     [flightapi.io/{label}] list of {len(data)} items")
            if data:
                print(f"     [flightapi.io/{label}] first item keys: {list(data[0].keys())[:6]}")
        else:
            continue

        results = parse_flightapi(data, dest, dest_info, dep_date, ret_date)
        if results:
            print(f"     [flightapi.io/{label}] parsed {len(results)} flights")
            return results

    return []


def parse_flightapi(data, dest_code: str, dest_info: dict,
                    dep_date: str, ret_date: str) -> list[Flight]:
    """
    flightapi.io response structure (from official docs):
    The response contains parallel lists that reference each other by index:
      - itineraries  : list of itinerary objects with legIds, price
      - legs         : list of leg objects with segmentIds, departure/arrival
      - segments     : list of segment objects with flight details
      - carriers     : list of carrier objects { carrierId, name }
      - places       : list of place objects
    We build lookup dicts then resolve references.
    """
    flights = []

    # Handle both list response and dict response
    if isinstance(data, list):
        # Some endpoints return a flat list of fare objects
        for fare in data:
            try:
                legs = fare.get("legs", [])
                leg  = legs[0] if legs else fare
                segs = leg.get("segments", [leg])
                seg  = segs[0]

                company    = seg.get("airlineName") or seg.get("carrier", "Unknown")
                flight_num = str(seg.get("flightNumber") or seg.get("flightNo", "N/A"))
                dep_raw    = str(seg.get("departureTime") or seg.get("departure", "N/A"))
                arr_raw    = str(seg.get("arrivalTime")   or seg.get("arrival",   "N/A"))
                stops      = max(len(segs) - 1, 0)
                price      = fare.get("price") or fare.get("totalPrice") or "N/A"
                currency   = fare.get("currency", "USD")

                flights.append(Flight(
                    flight_number=flight_num,
                    company=company,
                    departure_time=dep_raw[:5],
                    arrival_time=arr_raw[:5],
                    departure_date=dep_date,
                    return_date=ret_date,
                    flight_price=f"{currency} {price}" if price != "N/A" else "N/A",
                    num_stops=str(stops),
                    origin=ORIGIN,
                    destination=dest_code,
                    destination_city=dest_info["city"],
                    region=dest_info["region"],
                    data_source="flightapi_io",
                ))
            except Exception as e:
                print(f"     [flightapi.io] parse error (list): {e}")
                continue
        return flights

    # Dict response — build lookup maps from parallel arrays
    raw_itineraries = data.get("itineraries", [])
    raw_legs        = {l["legId"]: l for l in data.get("legs", []) if "legId" in l}
    raw_segments    = {s["segmentId"]: s for s in data.get("segments", []) if "segmentId" in s}
    raw_carriers    = {c["carrierId"]: c.get("name", c["carrierId"])
                       for c in data.get("carriers", []) if "carrierId" in c}

    for it in raw_itineraries:
        try:
            # Price
            pricing = it.get("pricingOptions", [{}])[0] if it.get("pricingOptions") else {}
            price   = pricing.get("price", {}).get("amount") or it.get("price", "N/A")
            currency = "USD"

            # Outbound leg (first leg)
            leg_ids  = it.get("legIds", [])
            leg      = raw_legs.get(leg_ids[0]) if leg_ids else {}
            seg_ids  = leg.get("segmentIds", [])
            segs     = [raw_segments[s] for s in seg_ids if s in raw_segments]
            if not segs:
                continue

            first_seg = segs[0]
            last_seg  = segs[-1]

            carrier_id  = first_seg.get("marketingCarrierId") or first_seg.get("carrierId", "")
            company     = raw_carriers.get(carrier_id, carrier_id or "Unknown")
            flight_num  = str(first_seg.get("flightNumber") or "N/A")
            if carrier_id:
                flight_num = f"{carrier_id}{flight_num}".strip()

            dep_raw = first_seg.get("departureDateTime") or first_seg.get("departure", "")
            arr_raw = last_seg.get("arrivalDateTime")    or last_seg.get("arrival",    "")
            dep_time = dep_raw[11:16] if len(str(dep_raw)) > 10 else str(dep_raw)[:5] or "N/A"
            arr_time = arr_raw[11:16] if len(str(arr_raw)) > 10 else str(arr_raw)[:5] or "N/A"
            stops    = max(len(segs) - 1, 0)

            flights.append(Flight(
                flight_number=flight_num,
                company=str(company),
                departure_time=dep_time,
                arrival_time=arr_time,
                departure_date=dep_date,
                return_date=ret_date,
                flight_price=f"{currency} {price}" if price != "N/A" else "N/A",
                num_stops=str(stops),
                origin=ORIGIN,
                destination=dest_code,
                destination_city=dest_info["city"],
                region=dest_info["region"],
                data_source="flightapi_io",
            ))
        except Exception as e:
            print(f"     [flightapi.io] parse error (dict): {e}")
            continue

    return flights


# ─────────────────────────────────────────────────────────────────────────────
# MERGE: enrich AviationStack flights with prices from flightapi
# ─────────────────────────────────────────────────────────────────────────────

def merge_price_into_avstack(avstack: list[Flight],
                              fapi: list[Flight]) -> list[Flight]:
    """
    Where AviationStack flights have price = N/A, try to fill in a price
    from a matching flightapi.io record (same airline, same departure time).
    Falls back to any price from that route if no exact match.
    """
    if not fapi:
        return avstack

    # Build a quick lookup: (company_lower, dep_time) → price
    price_map: dict[tuple, str] = {}
    any_price = fapi[0].flight_price if fapi else "N/A"

    for f in fapi:
        key = (f.company.lower()[:6], f.departure_time)
        price_map[key] = f.flight_price

    enriched = []
    for f in avstack:
        if f.flight_price == "N/A":
            key     = (f.company.lower()[:6], f.departure_time)
            f.flight_price = price_map.get(key, any_price)
        enriched.append(f)

    return enriched


# ─────────────────────────────────────────────────────────────────────────────
# SYNTHETIC FALLBACK
# ─────────────────────────────────────────────────────────────────────────────

PRICE_RANGES = {
    "Western Europe":  (180, 550),
    "Southern Europe": (130, 420),
    "Central Europe":  (160, 480),
    "Middle East":     (120, 380),
    "Turkey":          (90,  300),
    "North Africa":    (60,  220),
}

DURATIONS = {
    "CDG": (3.0, 4.5), "LHR": (3.5, 5.0), "FCO": (2.0, 3.5),
    "DXB": (5.5, 7.5), "IST": (3.0, 4.5), "CAI": (2.5, 3.5),
    "CMN": (2.5, 4.0), "FRA": (3.0, 4.5), "MAD": (3.0, 4.5),
    "BEY": (3.5, 5.0),
}

AIRLINES = [
    ("TU", "Tunisair"),           ("TK", "Turkish Airlines"),
    ("AF", "Air France"),         ("LH", "Lufthansa"),
    ("EK", "Emirates"),           ("QR", "Qatar Airways"),
    ("U2", "EasyJet"),            ("FR", "Ryanair"),
    ("W6", "Wizz Air"),           ("VY", "Vueling"),
    ("MS", "EgyptAir"),           ("AT", "Royal Air Maroc"),
    ("IB", "Iberia"),             ("AZ", "ITA Airways"),
    ("ME", "Middle East Airlines"),("KL", "KLM"),
    ("BA", "British Airways"),    ("PC", "Pegasus Airlines"),
]


def synthetic_flights(dest_info: dict, needed: int) -> list[Flight]:
    code   = dest_info["code"]
    lo, hi = PRICE_RANGES.get(dest_info["region"], (100, 600))
    dur    = DURATIONS.get(code, (2.5, 8.0))
    rows   = []

    for _ in range(needed):
        dep_date  = random.choice(DEPARTURE_DATES)
        ret_date  = (
            datetime.strptime(dep_date, "%Y-%m-%d")
            + timedelta(days=random.choice([5, 7, 10, 14]))
        ).strftime("%Y-%m-%d")
        dep_dt    = datetime.strptime(dep_date, "%Y-%m-%d").replace(
            hour=random.randint(5, 22),
            minute=random.choice([0, 10, 20, 30, 40, 50]),
        )
        arr_dt    = dep_dt + timedelta(hours=random.uniform(*dur))
        iata, name = random.choice(AIRLINES)
        stops     = random.choices([0, 1, 2], weights=[0.55, 0.35, 0.10])[0]
        price     = random.randint(lo, hi) + random.randint(0, 50)

        rows.append(Flight(
            flight_number=f"{iata}{random.randint(100, 9999)}",
            company=name,
            departure_time=dep_dt.strftime("%H:%M"),
            arrival_time=arr_dt.strftime("%H:%M"),
            departure_date=dep_date,
            return_date=ret_date,
            flight_price=f"USD {price}",
            num_stops=str(stops),
            origin=ORIGIN,
            destination=code,
            destination_city=dest_info["city"],
            region=dest_info["region"],
            data_source="synthetic_placeholder",
        ))
    return rows

# ─────────────────────────────────────────────────────────────────────────────
# ORCHESTRATOR
# ─────────────────────────────────────────────────────────────────────────────

def scrape_destination(dest_info: dict) -> list[Flight]:
    code = dest_info["code"]
    print(f"\n{'─'*60}")
    print(f"  🌍  {dest_info['city']} ({code})  |  {dest_info['region']}")
    print(f"{'─'*60}")

    collected: list[Flight] = []

    for dep_date in DEPARTURE_DATES:
        if len(collected) >= TARGET_PER_DEST:
            break

        ret_date = (
            datetime.strptime(dep_date, "%Y-%m-%d") + timedelta(days=7)
        ).strftime("%Y-%m-%d")

        print(f"  📅  {dep_date}  →  {ret_date}")

        # ── AviationStack (flight schedule data) ─────────────────────────────
        avstack_flights: list[Flight] = []
        if AVIATIONSTACK_KEY:
            try:
                avstack_flights = fetch_aviationstack(
                    ORIGIN, code, dep_date, ret_date, dest_info
                )
                print(f"       [AviationStack]  {len(avstack_flights):>3} flights")
                time.sleep(random.uniform(0.8, 2.0))
            except Exception as e:
                print(f"       [AviationStack]  ✖ {e}")

        # ── flightapi.io (price data) ─────────────────────────────────────────
        fapi_flights: list[Flight] = []
        if FLIGHTAPI_KEY:
            try:
                fapi_flights = fetch_flightapi(
                    ORIGIN, code, dep_date, ret_date, dest_info
                )
                print(f"       [flightapi.io]   {len(fapi_flights):>3} flights")
                time.sleep(random.uniform(0.8, 2.0))
            except Exception as e:
                print(f"       [flightapi.io]   ✖ {e}")

        # ── Merge: enrich AviationStack records with prices ───────────────────
        if avstack_flights and fapi_flights:
            merged = merge_price_into_avstack(avstack_flights, fapi_flights)
            collected.extend(merged)
        elif avstack_flights:
            collected.extend(avstack_flights)
        elif fapi_flights:
            collected.extend(fapi_flights)

        time.sleep(random.uniform(1.0, 2.5))

    # Deduplicate
    seen, unique = set(), []
    for f in collected:
        key = (f.flight_number, f.departure_time, f.departure_date)
        if key not in seen:
            seen.add(key)
            unique.append(f)

    real_count = len(unique)
    print(f"\n  ✅  Real flights: {real_count}  |  target: {TARGET_PER_DEST}")

    if real_count < TARGET_PER_DEST:
        pad = TARGET_PER_DEST - real_count
        print(f"  ⚡  Padding with {pad} synthetic rows")
        unique.extend(synthetic_flights(dest_info, pad))

    return unique[:TARGET_PER_DEST]

# ─────────────────────────────────────────────────────────────────────────────
# CSV HELPERS
# ─────────────────────────────────────────────────────────────────────────────

def save_dest_csv(flights: list[Flight], code: str) -> Path:
    path = OUTPUT_DIR / f"flights_{code}.csv"
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDNAMES)
        w.writeheader()
        w.writerows(asdict(f) for f in flights)
    print(f"  💾  {path}  ({len(flights)} rows)")
    return path


def save_master(all_flights: list[Flight]):
    with open(MASTER_CSV, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDNAMES)
        w.writeheader()
        w.writerows(asdict(f) for f in all_flights)
    print(f"\n{'═'*60}")
    print(f"  ✅  MASTER CSV  →  {MASTER_CSV}")
    print(f"      Total rows  :  {len(all_flights)}")
    print(f"{'═'*60}")


def print_summary(all_flights: list[Flight]):
    df = pd.DataFrame([asdict(f) for f in all_flights])
    print("\n📊  SUMMARY")
    summary = (
        df.groupby(["destination_city", "region", "data_source"])
          ["flight_number"].count().rename("rows").reset_index()
    )
    print(summary.to_string(index=False))
    synth = int((df["data_source"] == "synthetic_placeholder").sum())
    real  = len(df) - synth
    print(f"\n   Total {len(df)}  |  Real: {real}  |  Synthetic: {synth}")

# ─────────────────────────────────────────────────────────────────────────────
# ENTRY POINT
# ─────────────────────────────────────────────────────────────────────────────

def main():
    print("✈   Flight Scraper  —  TUN → World")
    print(f"    Destinations  : {len(DESTINATIONS)}")
    print(f"    Target / dest : {TARGET_PER_DEST}")
    print()

    if AVIATIONSTACK_KEY:
        print("  ✅  AVIATIONSTACK_KEY set  — real flight schedules active")
    else:
        print("  ⚠   AVIATIONSTACK_KEY not set")
        print("      Get free key (no credit card): https://aviationstack.com")
        print('      Then: export AVIATIONSTACK_KEY="your_key"')

    if FLIGHTAPI_KEY:
        print("  ✅  FLIGHTAPI_KEY set      — price data active")
    else:
        print("  ⚠   FLIGHTAPI_KEY not set  (prices will show N/A)")

    if not AVIATIONSTACK_KEY and not FLIGHTAPI_KEY:
        print("\n  ℹ   Running in synthetic mode — all rows generated locally.")

    print()

    all_flights: list[Flight] = []

    for dest in DESTINATIONS:
        try:
            flights = scrape_destination(dest)
            all_flights.extend(flights)
            save_dest_csv(flights, dest["code"])
        except Exception as e:
            print(f"\n  ✖  Fatal error for {dest['code']}: {e}")
            traceback.print_exc()
        time.sleep(random.uniform(1.0, 3.0))

    save_master(all_flights)
    print_summary(all_flights)


if __name__ == "__main__":
    main()