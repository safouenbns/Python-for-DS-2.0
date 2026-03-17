# ✈️ Flight Price Prediction — ML Pipeline

---

## Project Synopsis

An end-to-end ML pipeline that ingests round-trip flight pricing data from **flightapi.io**, processes it through EDA and feature engineering, trains a regression model tracked via MLflow, and serves predictions through a FastAPI endpoint.

- **Target:** Predict the cheapest round-trip price for near-future flights
- **Routes:** TUN → CDG · TUN → LHR · TUN → FCO
- **API:** flightapi.io (30 credits · 2 per request · 15 max calls)
- **Stack:** Python · Pandas · XGBoost · MLflow · FastAPI · Docker

---

## Installation & Setup

```bash
# 1. Clone & enter
git clone https://github.com/your-username/flight-price-prediction.git
cd flight-price-prediction

# 2. Virtual environment
python -m venv venv && source venv/bin/activate   # Windows: venv\Scripts\activate

# 3. Dependencies
pip install -r requirements.txt

# 4. Environment variables
cp .env.example .env   # then add your FLIGHTAPI_KEY, MLflow URI, etc.

# 5. MLflow server
mlflow server --backend-store-uri sqlite:///mlflow.db --port 5000

# 6. FastAPI server
uvicorn app.main:app --reload --port 8000   # docs at http://localhost:8000/docs
```

---

## Week Roadmap

| Week | Focus | Deliverable |
|------|-------|-------------|
| 1 | API integration & ingestion ✅ | `src/data/ingestion.py` + `data/raw/*.csv` |
| 2 | Data cleaning & preprocessing | `src/data/preprocessing.py` + `data/processed/flights_clean.csv` |
| 3 | Exploratory Data Analysis | `notebooks/01_EDA.ipynb` |
| 4 | Feature engineering | `src/features/build_features.py` + `notebooks/02_Feature_Engineering.ipynb` |
| 5 | Model training & MLflow tracking | `src/models/train.py` + MLflow experiment runs |
| 6 | FastAPI development | `app/` with `/predict`, `/health`, `/model-info` endpoints |
| 7 | Deployment & polish | Dockerfile + CI/CD + deployed API |

---

## Project Architecture

```
  flightapi.io
      │
      ▼
  data/cache/          ← JSON disk cache (saves credits on re-runs)
      │
      ▼
  data/raw/            ← flights_TUN_CDG.csv · flights_TUN_LHR.csv · flights_TUN_FCO.csv
      │
      ▼
  data/processed/      ← flights_clean.csv (cleaned + feature-engineered)
      │
      ▼
  MLflow               ← experiment tracking · model registry
      │
      ▼
  FastAPI              ← POST /predict → { predicted_price, currency, model_version }
```

| Component | Technology |
|-----------|-----------|
| Ingestion | Python · Requests |
| Processing | Pandas · Scikit-learn |
| Modeling | XGBoost · LightGBM |
| Tracking | MLflow |
| Serving | FastAPI · Uvicorn · Pydantic |
| Deployment | Docker |

---

## Repository Structure

```
flight-price-prediction/
│
├── data/
│   ├── raw/                    # Raw CSVs from ingestion (never edit)
│   └── processed/              # Cleaned data ready for modeling
│
├── notebooks/
│   ├── 01_EDA.ipynb
│   └── 02_modeling.ipynb
│
├── src/
│   ├── preprocessing.py
│   ├── scraper.py
│   └── train.py
│
├── api/
│   ├── main.py
│   ├── model.py
│   └── schemas.py
│
├── tests/
├── mlruns/                     # MLflow artifacts (auto-generated)
├── .env.example
├── requirements.txt
└── README.md
```

---

## How to Use This Repository

```bash
# Always dry-run first — costs 0 credits
python src/data/ingestion.py --dry-run

# Collect data (spend credits in stages)
python src/data/ingestion.py --max-requests 5    # 10 credits
python src/data/ingestion.py --max-requests 10   # remaining 20 credits

# Or target a single route
python src/data/ingestion.py --dep TUN --arr CDG

# Preprocess
python src/data/preprocessing.py --input data/raw/ --output data/processed/flights_clean.csv

# Explore
jupyter notebook notebooks/01_EDA.ipynb

# Train (MLflow server must be running)
python src/models/train.py --experiment-name flight-price-prediction

# Register best model
python src/models/register_model.py --run-id <run-id> --model-name flight-price-regressor

# Serve
uvicorn app.main:app --reload

# Predict
curl -X POST "http://localhost:8000/predict" \
  -H "Content-Type: application/json" \
  -d '{"dep_iata":"TUN","arr_iata":"CDG","departure_date":"2026-04-15","return_date":"2026-04-22","cabin_class":"Economy","num_adults":1}'
```