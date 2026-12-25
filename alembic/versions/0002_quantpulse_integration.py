"""QuantPulse integration migration: shared experiment registry and QuantLab domain tables.

Revision ID: 0002_quantpulse
Revises: 0001_initial
Create Date: 2026-12-25
"""

from typing import Sequence, Union

from alembic import op
from marketpulse.db import models  # noqa: F401
from marketpulse.db.session import Base
from quantlab import db_models as ql_models  # noqa: F401
from shared import db_models as shared_models  # noqa: F401

revision: str = "0002_quantpulse"
down_revision: Union[str, None] = "0001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)


def downgrade() -> None:
    bind = op.get_bind()
    for tbl in [
        "portfolio_performance",
        "backtest_trades",
        "backtest_runs",
        "trading_signals",
        "strategy_definitions",
        "portfolio_holdings",
        "portfolio_definitions",
        "corporate_actions",
        "ohlcv_observations",
        "instrument_metadata",
        "instruments",
        "exchanges",
        "application_audit_logs",
        "evaluation_results",
        "model_artifacts",
        "model_experiments",
        "datasets",
    ]:
        op.execute(f"DROP TABLE IF EXISTS {tbl} CASCADE")
