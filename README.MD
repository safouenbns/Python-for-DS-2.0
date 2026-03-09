# 🚦 Metro Interstate Traffic Volume — ML Pipeline

> Predicting hourly I-94 westbound traffic volume using weather, time, and holiday features.  
> **Dataset:** [UCI ML Repository](https://archive.ics.uci.edu/dataset/492/metro+interstate+traffic+volume) | 48,204 rows | Regression

---

## ⚙️ Installation & Setup

```bash
# 1. Clone & navigate
git clone https://github.com/your-username/metro-traffic-ml.git
cd metro-traffic-ml

# 2. Create virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Download dataset
python scripts/download_data.py

# 5. Launch MLflow UI
mlflow ui --port 5000

# 6. Start API
uvicorn app.main:app --reload --port 8000
```

---

## 🗓️ 7-Week Roadmap

| Week | Title |
|------|-------|
| 1 | Exploratory Data Analysis (EDA) |
| 2 | Data Preprocessing & Feature Engineering |
| 3 | Baseline Models & MLflow Setup |
| 4 | Advanced Models & Hyperparameter Tuning |
| 5 | Model Evaluation & Validation |
| 6 | FastAPI Development & Model Serving |
| 7 | Polish, Testing & Deployment Prep |

---

## 🏗️ Project Architecture

```
Raw Data → EDA → Feature Engineering → MLflow Training → Model Registry → FastAPI
```

---

## 📁 Repository Structure

```
metro-traffic-ml/
├── data/               # Raw and processed datasets
├── notebooks/          # Weekly EDA and modeling notebooks
├── src/                # Preprocessing, features, model logic
├── app/                # FastAPI application
├── scripts/            # Download and training scripts
├── tests/              # Unit and API tests
└── requirements.txt
```

---

## 🚀 How to Use

```bash
# Train models
python scripts/run_training.py

# Predict via API
curl -X POST "http://localhost:8000/predict" \
  -H "Content-Type: application/json" \
  -d '{"temp": 288.28, "rain_1h": 0.0, "snow_1h": 0.0,
       "clouds_all": 40, "weather_main": "Clouds",
       "holiday": "None", "date_time": "2024-03-09 08:00:00"}'
```

---

## 📄 Citation
```
Hogue, J. (2019). Metro Interstate Traffic Volume. UCI ML Repository. https://doi.org/10.24432/C5X60B
```