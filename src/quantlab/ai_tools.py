"""Allowlisted QuantLab analytical tools for the AI Research Assistant."""

from typing import Any, Dict, List

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from quantlab.backtester import run_sma_crossover_backtest
from quantlab.db_models import BacktestRun, Instrument, OHLCVObservation
from quantlab.returns import compute_log_returns, compute_simple_returns, compute_volatility_series
from quantlab.risk import (
    analyze_portfolio,
    compute_correlation_and_covariance,
    compute_risk_metrics,
)
from shared.db_models import EvaluationResult, ModelExperiment


def _load_instrument_df(db: Session, symbol: str) -> tuple[Instrument | None, pd.DataFrame]:
    inst = db.scalar(select(Instrument).where(Instrument.symbol == symbol.upper()))
    if inst is None:
        return None, pd.DataFrame()
    rows = db.execute(
        select(
            OHLCVObservation.observation_date,
            OHLCVObservation.open_price,
            OHLCVObservation.high_price,
            OHLCVObservation.low_price,
            OHLCVObservation.close_price,
            OHLCVObservation.volume,
        )
        .where(OHLCVObservation.instrument_id == inst.id)
        .order_by(OHLCVObservation.observation_date.asc())
    ).all()
    df = pd.DataFrame(
        [
            {
                "observation_date": r[0],
                "open_price": float(r[1]),
                "high_price": float(r[2]),
                "low_price": float(r[3]),
                "close_price": float(r[4]),
                "volume": int(r[5]),
            }
            for r in rows
        ]
    )
    return inst, df


def get_instrument_returns(db: Session, symbol: str) -> Dict[str, Any]:
    """Get simple/log return summary and risk metrics for a financial instrument."""
    inst, df = _load_instrument_df(db, symbol)
    if inst is None or df.empty:
        return {"found": False, "error": f"Instrument '{symbol.upper()}' not found or has no OHLCV data."}
    s_ret = compute_simple_returns(df["close_price"])
    l_ret = compute_log_returns(df["close_price"])
    risk = compute_risk_metrics(s_ret)
    return {
        "found": True,
        "symbol": inst.symbol,
        "period": f"{df['observation_date'].iloc[0]} to {df['observation_date'].iloc[-1]}",
        "observations": len(df),
        "mean_daily_simple_return_pct": round(float(s_ret.dropna().mean() * 100.0), 4),
        "mean_daily_log_return_pct": round(float(l_ret.dropna().mean() * 100.0), 4),
        **risk,
        "source": "PostgreSQL ohlcv_observations",
    }


def get_volatility_analysis(db: Session, symbol: str, window: int = 21) -> Dict[str, Any]:
    """Get historical and rolling annualized volatility for a financial instrument."""
    inst, df = _load_instrument_df(db, symbol)
    if inst is None or df.empty:
        return {"found": False, "error": f"Instrument '{symbol.upper()}' not found."}
    s_ret = compute_simple_returns(df["close_price"])
    vol = compute_volatility_series(s_ret, window=window, freq="1d")
    return {
        "found": True,
        "symbol": inst.symbol,
        "period": f"{df['observation_date'].iloc[0]} to {df['observation_date'].iloc[-1]}",
        "annualization_periods": vol["annualization_periods"],
        "window": vol["window"],
        "historical_annualized_volatility": vol["historical_annualized_volatility"],
        "latest_rolling_volatility": vol["latest_rolling_volatility"],
        "source": "PostgreSQL ohlcv_observations",
    }


def get_correlation_analysis(db: Session, symbols: List[str] | None = None) -> Dict[str, Any]:
    """Compute return correlation matrix across available instruments."""
    insts = db.scalars(select(Instrument).order_by(Instrument.symbol)).all()
    if symbols:
        sym_set = {s.upper() for s in symbols}
        insts = [i for i in insts if i.symbol in sym_set]
    series_map: Dict[str, pd.Series] = {}
    for inst in insts:
        _, df = _load_instrument_df(db, inst.symbol)
        if not df.empty:
            s = df.set_index("observation_date")["close_price"]
            series_map[inst.symbol] = compute_simple_returns(s)
    if len(series_map) < 2:
        return {"found": False, "error": "Need at least 2 instruments with OHLCV data for correlation."}
    ret_df = pd.DataFrame(series_map)
    res = compute_correlation_and_covariance(ret_df)
    return {"found": True, **res, "source": "PostgreSQL ohlcv_observations"}


def get_portfolio_metrics(db: Session, weights: Dict[str, float] | None = None) -> Dict[str, Any]:
    """Evaluate an equal-weighted or custom-weighted portfolio across stored instruments."""
    insts = db.scalars(select(Instrument).order_by(Instrument.symbol)).all()
    series_map: Dict[str, pd.Series] = {}
    for inst in insts:
        _, df = _load_instrument_df(db, inst.symbol)
        if not df.empty:
            s = df.set_index("observation_date")["close_price"]
            series_map[inst.symbol] = compute_simple_returns(s)
    if not series_map:
        return {"found": False, "error": "No instruments with OHLCV data found."}
    ret_df = pd.DataFrame(series_map)
    w = weights or {sym: 1.0 / len(series_map) for sym in series_map}
    res = analyze_portfolio(ret_df, w)
    return {"found": True, **res, "source": "PostgreSQL ohlcv_observations"}


def get_forecast_results(db: Session, symbol: str) -> Dict[str, Any]:
    """Retrieve saved financial forecasting experiment results for an instrument."""
    exps = db.scalars(
        select(ModelExperiment)
        .where(ModelExperiment.domain == "quant", ModelExperiment.experiment_code.ilike(f"%{symbol.upper()}%"))
        .order_by(ModelExperiment.executed_at.desc())
    ).all()
    if not exps:
        return {"found": False, "error": f"No financial forecast experiments recorded for '{symbol.upper()}'."}
    out = []
    for e in exps[:5]:
        ev = db.scalar(select(EvaluationResult).where(EvaluationResult.experiment_id == e.id))
        out.append(
            {
                "experiment_code": e.experiment_code,
                "model_name": e.model_name,
                "test_period": e.test_period,
                "metrics": ev.metrics_json if ev else {},
            }
        )
    return {"found": True, "symbol": symbol.upper(), "experiments": out, "source": "PostgreSQL model_experiments"}


def get_backtest_metrics(db: Session, symbol: str) -> Dict[str, Any]:
    """Run or retrieve SMA(20,50) backtest metrics with transaction costs for an instrument."""
    inst, df = _load_instrument_df(db, symbol)
    if inst is None or len(df) < 60:
        return {"found": False, "error": f"Instrument '{symbol.upper()}' not found or has < 60 bars."}
    latest_bt = db.scalar(
        select(BacktestRun).where(BacktestRun.instrument_id == inst.id).order_by(BacktestRun.created_at.desc())
    )
    if latest_bt is not None:
        return {
            "found": True,
            "symbol": inst.symbol,
            "period": f"{latest_bt.start_date} to {latest_bt.end_date}",
            "metrics": latest_bt.metrics_json,
            "source": "PostgreSQL backtest_runs",
        }
    bt = run_sma_crossover_backtest(df)
    return {
        "found": True,
        "symbol": inst.symbol,
        "strategy": bt.strategy_name,
        "final_equity_net": bt.final_equity_net,
        "benchmark_final_equity": bt.benchmark_final_equity,
        "total_trades": bt.total_trades,
        "metrics_net": bt.metrics_net,
        "execution_assumptions": bt.execution_assumptions,
        "source": "PostgreSQL ohlcv_observations + look-ahead-free backtester",
    }


def get_model_experiment(db: Session, experiment_code: str) -> Dict[str, Any]:
    """Retrieve a specific experiment record and its evaluation metrics."""
    exp = db.scalar(select(ModelExperiment).where(ModelExperiment.experiment_code == experiment_code))
    if exp is None:
        return {"found": False, "error": f"Experiment '{experiment_code}' not found."}
    ev = db.scalar(select(EvaluationResult).where(EvaluationResult.experiment_id == exp.id))
    return {
        "found": True,
        "experiment_code": exp.experiment_code,
        "domain": exp.domain,
        "model_name": exp.model_name,
        "target_variable": exp.target_variable,
        "train_period": exp.train_period,
        "test_period": exp.test_period,
        "metrics": ev.metrics_json if ev else {},
        "limitations": exp.limitations,
        "source": "PostgreSQL model_experiments",
    }


QUANT_TOOL_REGISTRY = {
    "get_instrument_returns": get_instrument_returns,
    "get_volatility_analysis": get_volatility_analysis,
    "get_correlation_analysis": get_correlation_analysis,
    "get_portfolio_metrics": get_portfolio_metrics,
    "get_forecast_results": get_forecast_results,
    "get_backtest_metrics": get_backtest_metrics,
    "get_model_experiment": get_model_experiment,
}

QUANT_TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "get_instrument_returns",
            "description": "Get simple/log return summary and risk metrics for a financial ticker symbol.",
            "parameters": {"type": "object", "properties": {"symbol": {"type": "string"}}, "required": ["symbol"]},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_volatility_analysis",
            "description": "Get annualized historical and rolling volatility for a financial ticker.",
            "parameters": {"type": "object", "properties": {"symbol": {"type": "string"}}, "required": ["symbol"]},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_correlation_analysis",
            "description": "Get return correlation and covariance matrices across financial instruments.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_portfolio_metrics",
            "description": "Get portfolio return, volatility, Sharpe, Sortino, and drawdown metrics.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_forecast_results",
            "description": "Get saved financial forecasting experiment metrics for a symbol.",
            "parameters": {"type": "object", "properties": {"symbol": {"type": "string"}}, "required": ["symbol"]},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_backtest_metrics",
            "description": "Get look-ahead-free SMA crossover backtest metrics for a symbol.",
            "parameters": {"type": "object", "properties": {"symbol": {"type": "string"}}, "required": ["symbol"]},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_model_experiment",
            "description": "Get details and evaluation metrics for a model experiment code.",
            "parameters": {"type": "object", "properties": {"experiment_code": {"type": "string"}}, "required": ["experiment_code"]},
        },
    },
]
