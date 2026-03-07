# ✈️ Flight Price Prediction

> End-to-end ML pipeline that scrapes real flight data, trains a regression model, and serves predictions via a REST API.
---
## 🧠 Overview

This project predicts flight ticket prices based on features like airline, route, stops, duration, and days until departure. Data is scraped live from Google Flights using Playwright — no static dataset required.

**Pipeline:** `Web Scraping → EDA → Model Training (MLflow) → FastAPI`

---

## 📁 Project Structure

```
flight-price-prediction/
├── data/
│   ├── raw/                # Raw scraped CSVs
│   └── processed/          # Cleaned data
├── notebooks/
│   ├── 01_EDA.ipynb
│   └── 02_modeling.ipynb
├── src/
│   ├── scraper.py          # Google Flights scraper
│   ├── preprocess.py       # Data cleaning & feature engineering
│   └── train.py            # Model training + MLflow logging
├── api/
│   ├── main.py             # FastAPI app
│   ├── model.py            # Model loading
│   └── schemas.py          # Input/output schemas
├── requirements.txt
└── README.md
```

---

## ⚙️ Installation

**Prerequisites:** Python 3.10+, Git

```bash
# Clone the repo
git clone https://github.com/your-username/flight-price-prediction.git
cd flight-price-prediction

# Create and activate virtual environment
python -m venv venv
source venv/bin/activate        # Mac/Linux
venv\Scripts\activate           # Windows

# Install dependencies
pip install -r requirements.txt
playwright install chromium
```

---

## 🚀 How to Run

> Run steps **in order.**

### 1. Scrape flight data
```bash
python src/scraper.py
```
Saves raw data to `data/raw/flights_YYYYMMDD.csv`.

### 2. Run EDA
```bash
jupyter notebook notebooks/01_EDA.ipynb
```
Explore and clean the data. Outputs `data/processed/flights_clean.csv`.

### 3. Train the model
```bash
python src/train.py
```
Trains and compares models, logs all runs to MLflow, saves the best model to `api/best_model.pkl`.

```bash
mlflow ui   # View experiments at http://localhost:5000
```

### 4. Start the API
```bash
cd api/
uvicorn main:app --reload
```
API runs at `http://localhost:8000` — interactive docs at `http://localhost:8000/docs`.

---

## 📡 API Usage

**`POST /predict`**

```json
// Request
{
  "airline": "IndiGo",
  "origin": "DEL",
  "destination": "BOM",
  "num_stops": 0,
  "duration_hours": 2.25,
  "days_to_departure": 14,
  "flight_class": "Economy"
}

// Response
{
  "predicted_price": 4823.50,
  "currency": "INR"
}
```

---

## 📈 Model Performance

| Model | RMSE | R² Score |
|---|---|---|
| Linear Regression | 1842.3 | 0.71 |
| Random Forest | 923.1 | 0.88 |
| **XGBoost** | **712.4** | **0.93** |
| LightGBM | 738.9 | 0.92 |

---

## 📄 License

MIT License — see [LICENSE](LICENSE) for details.