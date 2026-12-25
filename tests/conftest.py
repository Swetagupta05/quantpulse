"""Pytest fixtures for MarketPulse AI."""

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from marketpulse.api.main import app
from marketpulse.db import models  # noqa: F401
from marketpulse.db.session import Base, get_db
from quantlab import db_models as ql_models  # noqa: F401
from shared import db_models as shared_models  # noqa: F401

PROJECT_ROOT = Path(__file__).resolve().parents[1]
HISTORICAL_CSV = PROJECT_ROOT / "data" / "raw" / "retail_price.csv"


@pytest.fixture()
def db_session(tmp_path: Path):
    """Isolated SQLite database session for fast unit/integration tests."""
    db_file = tmp_path / "test_marketpulse.db"
    engine = create_engine(f"sqlite:///{db_file}", future=True)
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture()
def api_client(db_session: Session):
    """FastAPI TestClient wired to the isolated test DB."""
    def _override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


@pytest.fixture()
def pg_session():
    """Strict PostgreSQL session fixture (never falls back to SQLite)."""
    pg_url = os.environ.get("POSTGRES_TEST_URL") or os.environ.get("DATABASE_URL", "")
    require_pg = os.environ.get("REQUIRE_POSTGRES_TESTS", "0") == "1"

    if not pg_url.startswith("postgresql"):
        if require_pg:
            pytest.fail("REQUIRE_POSTGRES_TESTS=1 but no PostgreSQL URL is configured.")
        pytest.skip("PostgreSQL URL not configured locally; skipping PostgreSQL-only suite.")

    engine = create_engine(pg_url, future=True)
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception as exc:
        engine.dispose()
        if require_pg:
            pytest.fail(f"PostgreSQL connection required in CI but failed: {exc}")
        pytest.skip(f"Local PostgreSQL unreachable ({exc}); skipping PostgreSQL-only suite.")

    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    session = TestingSession()
    try:
        yield session
    finally:
        session.rollback()
        session.close()
        engine.dispose()
