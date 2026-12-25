"""Integration, End-to-End, and Regression tests for MarketPulse AI."""

from marketpulse.ai.evaluator import run_ai_evaluation
from marketpulse.config import get_settings
from marketpulse.ingestion.loader import ingest_historical_csv
from tests.conftest import HISTORICAL_CSV


def test_e2e_ingestion_api_and_ai_eval(api_client, db_session):
    # 1. Ingest historical dataset & verify idempotency
    res1 = ingest_historical_csv(db_session, HISTORICAL_CSV)
    assert res1["status"] == "COMPLETED"
    assert res1["accepted_rows"] == 676

    res2 = ingest_historical_csv(db_session, HISTORICAL_CSV)
    assert res2["status"] == "SKIPPED_ALREADY_INGESTED"

    # 2. Health & Overview
    r_health = api_client.get("/health")
    assert r_health.status_code == 200
    assert r_health.json()["database"] == "connected"

    r_ov = api_client.get("/overview")
    assert r_ov.status_code == 200
    assert r_ov.json()["total_products"] == 52

    # 3. Products & Retailers
    r_prods = api_client.get("/products?limit=100")
    assert r_prods.status_code == 200
    assert len(r_prods.json()) == 52

    # 4. Admin protection check
    r_unauth = api_client.post(
        "/products",
        json={"product_code": "new1", "title": "Test", "category_slug": "bed_bath_table"},
    )
    assert r_unauth.status_code == 401

    admin_key = get_settings().api_admin_key
    r_auth = api_client.post(
        "/products",
        headers={"X-API-Key": admin_key},
        json={"product_code": "new1", "title": "Test Product", "category_slug": "bed_bath_table"},
    )
    assert r_auth.status_code == 201

    # 5. Analytics endpoints
    r_bm = api_client.get("/analytics/benchmark?product_code=bed1")
    assert r_bm.status_code == 200
    assert r_bm.json()["competitor_count"] >= 1

    r_tr = api_client.get("/analytics/trends?category=health_beauty")
    assert r_tr.status_code == 200
    assert r_tr.json()["count"] > 0

    r_vol = api_client.get("/analytics/volatility?product_code=bed1")
    assert r_vol.status_code == 200

    r_fc = api_client.post("/forecast", json={"product_code": "bed1"})
    assert r_fc.status_code == 200

    r_sim = api_client.post(
        "/recommendations/simulate",
        json={
            "product_code": "bed1",
            "current_price": 45.95,
            "proposed_price": 42.0,
            "unit_cost": 25.0,
            "baseline_quantity": 10.0,
        },
    )
    assert r_sim.status_code == 200
    assert r_sim.json()["recommendation"] is not None

    r_rep = api_client.post("/reports/generate", json={"report_type": "market_overview"})
    assert r_rep.status_code == 200
    assert "Total Products" in r_rep.json()["summary_markdown"]

    # 6. AI Query & 30-question evaluation suite
    r_ai = api_client.post("/ai/query", json={"question": "What is the benchmark for bed1?"})
    assert r_ai.status_code == 200
    assert r_ai.json()["tool_used"] == "get_product_benchmark"

    eval_report = run_ai_evaluation(db_session)
    assert eval_report["total_questions"] == 30
    assert eval_report["tool_selection_accuracy_pct"] >= 90.0
    assert eval_report["unsupported_claim_rate_pct"] == 0.0
