"""Normalized SQLAlchemy 2.0 ORM models for the QuantLab financial domain."""

from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any, Dict, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from marketpulse.db.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Exchange(Base):
    __tablename__ = "exchanges"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    exchange_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    timezone_name: Mapped[str] = mapped_column(String(64), default="America/New_York", nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)


class Instrument(Base):
    __tablename__ = "instruments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(256), nullable=False)
    asset_class: Mapped[str] = mapped_column(String(64), default="EQUITY", nullable=False)
    exchange_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("exchanges.id", ondelete="SET NULL"), nullable=True
    )
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    is_benchmark: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class InstrumentMetadata(Base):
    __tablename__ = "instrument_metadata"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    instrument_id: Mapped[int] = mapped_column(
        ForeignKey("instruments.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    sector: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    industry: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    extra_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)


class OHLCVObservation(Base):
    __tablename__ = "ohlcv_observations"
    __table_args__ = (
        UniqueConstraint("instrument_id", "observation_date", "interval", name="uq_ohlcv_inst_date_int"),
        Index("ix_ohlcv_inst_date", "instrument_id", "observation_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    instrument_id: Mapped[int] = mapped_column(
        ForeignKey("instruments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    ingestion_run_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("ingestion_runs.id", ondelete="SET NULL"), nullable=True
    )
    observation_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    interval: Mapped[str] = mapped_column(String(16), default="1d", nullable=False)
    open_price: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    high_price: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    low_price: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    close_price: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    adj_close_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 4), nullable=True)
    volume: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_adjusted: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    source_name: Mapped[str] = mapped_column(String(64), default="yfinance", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class CorporateAction(Base):
    __tablename__ = "corporate_actions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    instrument_id: Mapped[int] = mapped_column(
        ForeignKey("instruments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    action_date: Mapped[date] = mapped_column(Date, nullable=False)
    action_type: Mapped[str] = mapped_column(String(32), nullable=False)  # DIVIDEND | SPLIT
    value: Mapped[Decimal] = mapped_column(Numeric(14, 6), nullable=False)


class PortfolioDefinition(Base):
    __tablename__ = "portfolio_definitions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    rebalance_frequency: Mapped[str] = mapped_column(String(32), default="NONE", nullable=False)
    risk_free_rate: Mapped[float] = mapped_column(Float, default=0.04, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PortfolioHolding(Base):
    __tablename__ = "portfolio_holdings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    portfolio_id: Mapped[int] = mapped_column(
        ForeignKey("portfolio_definitions.id", ondelete="CASCADE"), nullable=False
    )
    instrument_id: Mapped[int] = mapped_column(
        ForeignKey("instruments.id", ondelete="CASCADE"), nullable=False
    )
    weight: Mapped[float] = mapped_column(Float, nullable=False)


class StrategyDefinition(Base):
    __tablename__ = "strategy_definitions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    strategy_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    parameters_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)


class TradingSignal(Base):
    __tablename__ = "trading_signals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    strategy_id: Mapped[int] = mapped_column(
        ForeignKey("strategy_definitions.id", ondelete="CASCADE"), nullable=False
    )
    instrument_id: Mapped[int] = mapped_column(
        ForeignKey("instruments.id", ondelete="CASCADE"), nullable=False
    )
    signal_date: Mapped[date] = mapped_column(Date, nullable=False)
    signal_value: Mapped[int] = mapped_column(Integer, nullable=False)  # -1, 0, 1


class BacktestRun(Base):
    __tablename__ = "backtest_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    strategy_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("strategy_definitions.id", ondelete="SET NULL"), nullable=True
    )
    instrument_id: Mapped[int] = mapped_column(
        ForeignKey("instruments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    initial_capital: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    transaction_cost_bps: Mapped[float] = mapped_column(Float, default=10.0, nullable=False)
    slippage_bps: Mapped[float] = mapped_column(Float, default=5.0, nullable=False)
    metrics_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class BacktestTrade(Base):
    __tablename__ = "backtest_trades"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    backtest_run_id: Mapped[int] = mapped_column(
        ForeignKey("backtest_runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    trade_date: Mapped[date] = mapped_column(Date, nullable=False)
    side: Mapped[str] = mapped_column(String(8), nullable=False)  # BUY | SELL
    price: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    shares: Mapped[float] = mapped_column(Float, nullable=False)
    cost_paid: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)


class PortfolioPerformance(Base):
    __tablename__ = "portfolio_performance"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    portfolio_id: Mapped[int] = mapped_column(
        ForeignKey("portfolio_definitions.id", ondelete="CASCADE"), nullable=False
    )
    metrics_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
