# MarketPulse AI – Competitive Market Intelligence & Pricing Decision Platform

## 1. Introduction
**MarketPulse AI** is a modular monolithic market intelligence, quantitative pricing analytics, and decision-support platform. It collects, validates, stores, and analyzes retail pricing and demand data to deliver evidence-backed competitive positioning and pricing recommendations.

## 2. Business Problem
Retail analysts and pricing teams often lack a unified, auditable workflow to:
- Compare own-store prices against matched competitor listings without specification mismatches.
- Distinguish verified market observations from model estimates and what-if simulations.
- Evaluate price elasticity and demand forecasts with honest baseline comparisons and data-sufficiency warnings.

## 3. Key Features
- **Reproducible Data Engineering**: Schema validation, duplicate detection, product matching with specification-mismatch protection, anomaly flagging (without silently deleting outliers), and idempotent ingestion.
- **Normalized PostgreSQL Warehouse**: 14 normalized tables managed with SQLAlchemy 2.0 and Alembic, plus 10 analytical SQL queries using CTEs and window functions.
- **Quantitative Analytics Engine**: Competitive benchmarking, discount analysis, price volatility, historical trends, log-log price elasticity, chronological demand forecasting, interactive pricing simulator, and explainable recommendations.
- **FastAPI Backend**: Dependency-injected REST API with Pydantic validation, structured logging, OpenAPI docs, and `X-API-Key` protection for administrative routes.
- **9-Page Streamlit + Plotly Dashboard**: Executive Overview, Competitive Benchmarking, Product Intelligence, Category Intelligence, Historical Trends, Demand Analytics, Pricing Simulator, Research Reports (CSV & PDF export), and Data Quality & Sources.
- **React + TypeScript Research Console**: Supplementary Vite + Tailwind CSS app for product catalogue management, verified observation submission, matching review, suspicious record approval, and data source management.
- **Evidence-Grounded AI Assistant**: OpenRouter-compatible tool-calling assistant with deterministic offline fallback, restricted to 7 allowlisted analytical tools (no unrestricted SQL), evaluated on 30 test questions.
- **Optional Voice Extension**: Isolated Whisper STT + Kokoro TTS + FFmpeg wrapper with graceful fallback when speech packages are not installed.

## 4. Technology Stack
- **Backend & Data**: Python, Pandas, NumPy, PostgreSQL, SQLAlchemy 2.0, Alembic, Pydantic, FastAPI, Uvicorn
- **Analytics & ML**: Scikit-learn, Statsmodels, ReportLab
- **Primary Dashboard**: Streamlit, Plotly
- **Supplementary Frontend**: React 19, TypeScript, Vite, Tailwind CSS, React Router
- **AI & Voice**: OpenRouter-compatible provider abstraction, FFmpeg, optional Whisper/Kokoro
- **Quality & Ops**: Pytest, Ruff, Docker, Docker Compose, GitHub Actions

## 5. Architecture Diagram
```mermaid
flowchart LR
    Sources["Data Sources<br/>(retail_price.csv / Manual / CSV)"] --> Pipeline["Data Engineering<br/>(Validation, Matching, Anomaly Flags)"]
    Pipeline --> DB[("PostgreSQL 18<br/>14 Normalized Tables")]
    DB --> Analytics["Quantitative Engine<br/>(Benchmark, Elasticity, Forecast, Sim)"]
    Analytics --> API["FastAPI REST API"]
    API --> Streamlit["Streamlit 9-Page Dashboard"]
    API --> React["React + TS Console"]
    API --> AI["AI Assistant<br/>(7 Allowlisted Tools)"]
```

## 6. Dataset Information
- **Historical Benchmark**: `data/raw/retail_price.csv` from [ayush714/retail-price-optimization](https://github.com/ayush714/retail-price-optimization) — **676 records**, **30 columns**, **52 unique products**, **9 categories**, **Jan 2017 – Aug 2018**.
- **Supplementary Competitor Template**: `data/raw/competitor_observations_template.csv` (standard 17-field observation schema).
- See [DATA_SOURCES.md](DATA_SOURCES.md) and [DATA_DICTIONARY.md](DATA_DICTIONARY.md) for full details.

## 7. Setup & Environment Configuration
```powershell
python -m venv .venv
.venv\Scripts\pip.exe install -r requirements.txt
copy .env.example .env
# Edit .env with your local PostgreSQL password in DATABASE_URL
```

## 8. Database Setup & Ingestion
```powershell
.venv\Scripts\alembic.exe upgrade head
$env:PYTHONPATH="src"
.venv\Scripts\python.exe -c "from pathlib import Path; from marketpulse.db.session import SessionLocal; from marketpulse.ingestion.loader import ingest_historical_csv; db=SessionLocal(); print(ingest_historical_csv(db, Path('data/raw/retail_price.csv')))"
```

## 9. Application Startup
- **FastAPI**: `$env:PYTHONPATH="src"; .venv\Scripts\uvicorn.exe marketpulse.api.main:app --host 0.0.0.0 --port 8000`
- **Streamlit**: `.venv\Scripts\streamlit.exe run streamlit_app/app.py --server.port 8501`
- **React Console**: `cd frontend; npm install; npm run dev`
- **Docker Compose**: `docker compose up --build -d` (see [DEPLOYMENT.md](DEPLOYMENT.md))

## 10. API Usage
Interactive docs available at `http://localhost:8000/docs`. See [API_REFERENCE.md](API_REFERENCE.md).

## 11. Testing Instructions
```powershell
.venv\Scripts\pytest.exe
.venv\Scripts\ruff.exe check src tests
cd frontend; npm run build
```

## 12. Actual Analytical Findings
- **Benchmarking**: 29 of 52 products are priced above competitor mean (average gap `+36.51%`).
- **Validation Audit**: 75 rows flagged (`PRICE_TOTAL_MISMATCH`) where `qty * unit_price != total_price` due to monthly unit-price averaging; 79 total warnings preserved transparently.
- **AI Evaluation**: 100.0% tool selection accuracy, 100.0% numerical correctness, 0.0% unsupported claim rate across 30 questions.
- See [BUSINESS_FINDINGS.md](BUSINESS_FINDINGS.md) and [MODEL_EVALUATION.md](MODEL_EVALUATION.md).

## 13. Limitations & Future Improvements
- Historical dataset contains monthly aggregates (9–17 months per product), limiting seasonal forecasting.
- Local PostgreSQL 18 requires configuring the instance password in `.env`; Docker is not installed in the current Windows environment (`docker-compose.yml` is provided and CI-ready).
- Future work: scheduled permitted retailer feed adapters and live Whisper/Kokoro voice model weights.
