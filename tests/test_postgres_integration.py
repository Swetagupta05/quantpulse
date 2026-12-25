"""PostgreSQL-specific integration tests (schema, constraints, transactions, STDDEV_POP, idempotency)."""

from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError

from marketpulse.db.models import Category, Product
from marketpulse.db.queries import (
    category_wise_pricing,
    competitor_coverage,
    monthly_price_changes,
    retailer_price_volatility,
    top_products_by_price_gap,
)
from marketpulse.ingestion.loader import ingest_historical_csv
from quantlab.ingestion import ingest_ohlcv_csv
from tests.conftest import HISTORICAL_CSV

EXPECTED_TABLES = {
    "categories",
    "brands",
    "products",
    "retailers",
    "retailer_product_listings",
    "product_matches",
    "price_observations",
    "sales_observations",
    "data_sources",
    "ingestion_runs",
    "validation_issues",
    "forecast_runs",
    "recommendations",
    "research_reports",
    "datasets",
    "model_experiments",
    "model_artifacts",
    "evaluation_results",
    "application_audit_logs",
    "exchanges",
    "instruments",
    "instrument_metadata",
    "ohlcv_observations",
    "corporate_actions",
    "portfolio_definitions",
    "portfolio_holdings",
    "strategy_definitions",
    "trading_signals",
    "backtest_runs",
    "backtest_trades",
    "portfolio_performance",
}


@pytest.mark.postgres
def test_postgres_schema_constraints_and_indexes(pg_session):
    ver = pg_session.execute(text("SELECT version()")).scalar()
    assert ver is not None and "PostgreSQL" in ver

    tables = set(
        pg_session.execute(
            text("SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'")
        ).scalars().all()
    )
    missing = EXPECTED_TABLES - tables
    assert not missing, f"Missing tables after Alembic upgrade: {missing}"

    fk_count = pg_session.execute(
        text("SELECT COUNT(*) FROM pg_constraint WHERE contype = 'f'")
    ).scalar()
    uq_count = pg_session.execute(
        text("SELECT COUNT(*) FROM pg_constraint WHERE contype = 'u'")
    ).scalar()
    idx_count = pg_session.execute(
        text("SELECT COUNT(*) FROM pg_indexes WHERE schemaname = 'public'")
    ).scalar()
    assert fk_count >= 20
    assert uq_count >= 8
    assert idx_count >= 25


@pytest.mark.postgres
def test_postgres_transactions_constraints_and_precision(pg_session):
    cat = Category(slug="pg_test_cat", display_name="PG Test Cat")
    pg_session.add(cat)
    pg_session.flush()

    prod = Product(
        product_code="pg_prod_1",
        title="PG Test Product",
        category_id=cat.id,
        unit_cost=Decimal("12.3456"),
    )
    pg_session.add(prod)
    pg_session.commit()

    fetched = pg_session.scalar(select(Product).where(Product.product_code == "pg_prod_1"))
    assert fetched is not None
    assert fetched.unit_cost == Decimal("12.3456")

    # Transaction rollback check
    pg_session.add(Category(slug="pg_rollback_cat", display_name="Rollback"))
    pg_session.rollback()
    assert pg_session.scalar(select(Category).where(Category.slug == "pg_rollback_cat")) is None

    # Foreign-key constraint enforcement
    pg_session.add(Product(product_code="bad_fk", title="Bad FK", category_id=999999))
    with pytest.raises(IntegrityError):
        pg_session.commit()
    pg_session.rollback()


@pytest.mark.postgres
def test_postgres_ingestion_idempotency_and_analytical_sql(pg_session):
    # Retail ingestion & idempotency via PostgreSQL ON CONFLICT DO NOTHING
    r1 = ingest_historical_csv(pg_session, HISTORICAL_CSV)
    assert r1["status"] == "COMPLETED"
    assert r1["accepted_rows"] == 676

    r2 = ingest_historical_csv(pg_session, HISTORICAL_CSV)
    assert r2["status"] == "SKIPPED_ALREADY_INGESTED"

    # QuantLab OHLCV ingestion & idempotency
    q1 = ingest_ohlcv_csv(pg_session, Path("data/raw/quant/SPY_1d.csv"), symbol="SPY", is_benchmark=True)
    assert q1["status"] == "COMPLETED"
    assert q1["accepted_rows"] == 501

    q2 = ingest_ohlcv_csv(pg_session, Path("data/raw/quant/SPY_1d.csv"), symbol="SPY")
    assert q2["status"] == "SKIPPED_ALREADY_INGESTED"

    # PostgreSQL-specific STDDEV_POP, DATE_TRUNC, LAG, CTEs
    cats = category_wise_pricing(pg_session)
    assert len(cats) == 9
    assert all(c["price_stddev"] is not None for c in cats)

    vol = retailer_price_volatility(pg_session)
    assert len(vol) == 4
    assert all(v["coeff_variation_pct"] is not None for v in vol)

    mom = monthly_price_changes(pg_session, product_code="bed1")
    assert len(mom) > 0

    gaps = top_products_by_price_gap(pg_session, limit=10)
    assert len(gaps) == 10

    cov = competitor_coverage(pg_session)
    assert len(cov) == 4
