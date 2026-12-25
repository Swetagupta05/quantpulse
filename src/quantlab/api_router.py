"""FastAPI routers for QuantLab (/api/v1/quant/*) and Shared Experiments (/api/v1/experiments/*)."""

from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from marketpulse.api.dependencies import require_admin_key
from marketpulse.db.session import get_db
from quantlab.ai_tools import (
    _load_instrument_df,
    get_correlation_analysis,
    get_instrument_returns,
    get_portfolio_metrics,
    get_volatility_analysis,
)
from quantlab.backtester import run_sma_crossover_backtest
from quantlab.db_models import BacktestRun, BacktestTrade, Instrument
from quantlab.indicators import (
    compute_atr,
    compute_bollinger_bands,
    compute_ema,
    compute_macd,
    compute_rsi,
    compute_sma,
)
from quantlab.ingestion import fetch_and_save_yfinance_csv, ingest_ohlcv_csv
from shared.db_models import DatasetRegistry, EvaluationResult, ModelExperiment
from shared.ml.experiments import register_experiment
from shared.ml.financial_models import run_financial_ml_benchmark

quant_router = APIRouter(prefix="/api/v1/quant", tags=["QuantLab"])
experiments_router = APIRouter(prefix="/api/v1/experiments", tags=["Experiments"])
data_router = APIRouter(prefix="/api/v1/data", tags=["Shared Data"])


class BacktestRequest(BaseModel):
    symbol: str
    fast_window: int = Field(default=20, ge=2, le=100)
    slow_window: int = Field(default=50, ge=5, le=250)
    initial_capital: float = Field(default=100000.0, gt=0)
    transaction_cost_bps: float = Field(default=10.0, ge=0)
    slippage_bps: float = Field(default=5.0, ge=0)


class PortfolioRequest(BaseModel):
    weights: Optional[Dict[str, float]] = None


class QuantIngestRequest(BaseModel):
    symbol: str
    period: str = "2y"


@quant_router.get("/instruments")
def list_instruments(db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    insts = db.scalars(select(Instrument).order_by(Instrument.symbol)).all()
    return [
        {
            "id": i.id,
            "symbol": i.symbol,
            "name": i.name,
            "asset_class": i.asset_class,
            "currency": i.currency,
            "is_benchmark": i.is_benchmark,
        }
        for i in insts
    ]


@quant_router.post("/ingest", status_code=201)
def ingest_symbol(
    payload: QuantIngestRequest,
    db: Session = Depends(get_db),
    _: str = Depends(require_admin_key),
) -> Dict[str, Any]:
    out_dir = Path("data/raw/quant")
    csv_path = fetch_and_save_yfinance_csv(payload.symbol.upper(), out_dir, period=payload.period)
    return ingest_ohlcv_csv(db, csv_path, symbol=payload.symbol.upper())


@quant_router.get("/ohlcv/{symbol}")
def get_ohlcv(
    symbol: str,
    limit: int = Query(default=252, ge=1, le=2000),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    inst, df = _load_instrument_df(db, symbol)
    if inst is None:
        raise HTTPException(status_code=404, detail=f"Instrument '{symbol}' not found.")
    tail = df.tail(limit).copy()
    tail["observation_date"] = tail["observation_date"].astype(str)
    return {"symbol": inst.symbol, "count": len(tail), "bars": tail.to_dict(orient="records")}


@quant_router.get("/returns/{symbol}")
def instrument_returns(symbol: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    res = get_instrument_returns(db, symbol)
    if not res.get("found"):
        raise HTTPException(status_code=404, detail=res.get("error"))
    return res


@quant_router.get("/volatility/{symbol}")
def instrument_volatility(
    symbol: str,
    window: int = Query(default=21, ge=5, le=252),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    res = get_volatility_analysis(db, symbol, window=window)
    if not res.get("found"):
        raise HTTPException(status_code=404, detail=res.get("error"))
    return res


@quant_router.get("/indicators/{symbol}")
def instrument_indicators(
    symbol: str,
    limit: int = Query(default=120, ge=10, le=1000),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    inst, df = _load_instrument_df(db, symbol)
    if inst is None or df.empty:
        raise HTTPException(status_code=404, detail=f"Instrument '{symbol}' not found.")
    close = df["close_price"]
    df["sma_20"] = compute_sma(close, 20)
    df["ema_20"] = compute_ema(close, 20)
    df["rsi_14"] = compute_rsi(close, 14)
    macd_df = compute_macd(close)
    bb_df = compute_bollinger_bands(close)
    df["atr_14"] = compute_atr(df["high_price"], df["low_price"], close, 14)
    merged = pd.concat([df, macd_df, bb_df], axis=1).tail(limit)
    merged["observation_date"] = merged["observation_date"].astype(str)
    return {"symbol": inst.symbol, "rows": merged.where(pd.notna(merged), None).to_dict(orient="records")}


@quant_router.get("/correlation")
def correlation_matrix(db: Session = Depends(get_db)) -> Dict[str, Any]:
    return get_correlation_analysis(db)


@quant_router.post("/portfolio/analyze")
def portfolio_analyze(payload: PortfolioRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    return get_portfolio_metrics(db, weights=payload.weights)


@quant_router.post("/backtest")
def run_backtest(payload: BacktestRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    inst, df = _load_instrument_df(db, payload.symbol)
    if inst is None or len(df) < payload.slow_window + 5:
        raise HTTPException(status_code=400, detail="Insufficient OHLCV data for backtest.")
    bt = run_sma_crossover_backtest(
        df,
        fast_window=payload.fast_window,
        slow_window=payload.slow_window,
        initial_capital=payload.initial_capital,
        transaction_cost_bps=payload.transaction_cost_bps,
        slippage_bps=payload.slippage_bps,
    )
    run_row = BacktestRun(
        instrument_id=inst.id,
        start_date=df["observation_date"].iloc[0],
        end_date=df["observation_date"].iloc[-1],
        initial_capital=payload.initial_capital,
        transaction_cost_bps=payload.transaction_cost_bps,
        slippage_bps=payload.slippage_bps,
        metrics_json={
            "strategy_name": bt.strategy_name,
            "final_equity_net": bt.final_equity_net,
            "final_equity_gross": bt.final_equity_gross,
            "benchmark_final_equity": bt.benchmark_final_equity,
            "metrics_net": bt.metrics_net,
        },
    )
    db.add(run_row)
    db.flush()
    for t in bt.trades[:100]:
        db.add(
            BacktestTrade(
                backtest_run_id=run_row.id,
                trade_date=pd.to_datetime(t["date"]).date(),
                side=str(t["side"]),
                price=t["price"],
                shares=1.0,
                cost_paid=t["cost_paid"],
            )
        )
    db.commit()
    return bt.__dict__


@quant_router.post("/forecast/{symbol}")
def run_quant_forecast(symbol: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    inst, df = _load_instrument_df(db, symbol)
    if inst is None or df.empty:
        raise HTTPException(status_code=404, detail=f"Instrument '{symbol}' not found.")
    res = run_financial_ml_benchmark(df)
    if res.get("sufficient_data"):
        best = res["models"][0]
        exp_code = f"quant_{inst.symbol}_{best['model_name']}_{len(df)}"
        register_experiment(
            db=db,
            experiment_code=exp_code,
            domain="quant",
            target_variable="next_day_simple_return",
            model_name=best["model_name"],
            hyperparameters={"features": res["feature_cols"]},
            feature_config={"features": res["feature_cols"]},
            train_period=res["train_period"],
            test_period=res["test_period"],
            metrics=best["metrics"],
            baseline_comparison={"models": res["models"]},
            limitations="Daily equity returns have low predictability; evaluated strictly on chronological holdout.",
        )
    return res


@experiments_router.get("")
def list_experiments(
    domain: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    stmt = select(ModelExperiment).order_by(ModelExperiment.executed_at.desc())
    if domain:
        stmt = stmt.where(ModelExperiment.domain == domain)
    exps = db.scalars(stmt).all()
    out = []
    for e in exps:
        ev = db.scalar(select(EvaluationResult).where(EvaluationResult.experiment_id == e.id))
        out.append(
            {
                "id": e.id,
                "experiment_code": e.experiment_code,
                "domain": e.domain,
                "model_name": e.model_name,
                "target_variable": e.target_variable,
                "train_period": e.train_period,
                "test_period": e.test_period,
                "random_seed": e.random_seed,
                "metrics": ev.metrics_json if ev else {},
                "limitations": e.limitations,
                "executed_at": e.executed_at.isoformat(),
            }
        )
    return out


@data_router.get("/datasets")
def list_datasets(
    domain: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    stmt = select(DatasetRegistry).order_by(DatasetRegistry.retrieved_at.desc())
    if domain:
        stmt = stmt.where(DatasetRegistry.domain == domain)
    rows = db.scalars(stmt).all()
    return [
        {
            "id": d.id,
            "dataset_code": d.dataset_code,
            "domain": d.domain,
            "collection_method": d.collection_method,
            "coverage_start": d.coverage_start,
            "coverage_end": d.coverage_end,
            "original_record_count": d.original_record_count,
            "accepted_record_count": d.accepted_record_count,
            "rejected_record_count": d.rejected_record_count,
            "retrieved_at": d.retrieved_at.isoformat(),
        }
        for d in rows
    ]
