# Testing Guide

## Test Suite Structure
- `tests/test_analytics_unit.py`: Unit tests for benchmarking, discounts, volatility, trends, elasticity, forecasting, pricing simulator, recommendations, product matching (spec-mismatch guard), and `retail_price.csv` validation audit.
- `tests/test_api_and_e2e.py`: End-to-end integration tests covering idempotent CSV ingestion, FastAPI endpoints, admin key enforcement, report generation, and the 30-question AI evaluation suite.

## Running Tests
```powershell
.venv\Scripts\pytest.exe
.venv\Scripts\ruff.exe check src tests
```

## Frontend Build Verification
```powershell
cd frontend
npm run build
```
