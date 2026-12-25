# Deployment Guide

## Local Development (Without Docker)
1. **PostgreSQL**: Ensure PostgreSQL is running on `localhost:5432` and create database `marketpulse`.
2. **Environment**: Copy `.env.example` to `.env` and configure `DATABASE_URL` and `API_ADMIN_KEY`.
3. **Migrations**:
   ```powershell
   .venv\Scripts\alembic.exe upgrade head
   ```
4. **Ingest Historical Benchmark**:
   ```powershell
   $env:PYTHONPATH="src"; .venv\Scripts\python.exe -c "from pathlib import Path; from marketpulse.db.session import SessionLocal; from marketpulse.ingestion.loader import ingest_historical_csv; db=SessionLocal(); print(ingest_historical_csv(db, Path('data/raw/retail_price.csv')))"
   ```
5. **Start Services**:
   - FastAPI: `$env:PYTHONPATH="src"; .venv\Scripts\uvicorn.exe marketpulse.api.main:app --host 0.0.0.0 --port 8000`
   - Streamlit: `.venv\Scripts\streamlit.exe run streamlit_app/app.py --server.port 8501`
   - React Console: `cd frontend; npm run dev`

## Docker Compose Deployment
```bash
cp .env.example .env
docker compose up --build -d
```
Services:
- PostgreSQL: `localhost:5432` (persistent `pgdata` volume + health check)
- FastAPI: `http://localhost:8000/docs`
- Streamlit Dashboard: `http://localhost:8501`
- React Management Console: `http://localhost:5173`
