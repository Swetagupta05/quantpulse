"""Unit, integration, and E2E tests for QuantLab, shared ML/LSTM, and QuantPulse API."""

from pathlib import Path

import numpy as np
import pandas as pd

from quantlab.backtester import run_sma_crossover_backtest
from quantlab.indicators import (
    compute_atr,
    compute_bollinger_bands,
    compute_ema,
    compute_macd,
    compute_rsi,
    compute_sma,
)
from quantlab.ingestion import ingest_ohlcv_csv, validate_ohlcv_dataframe
from quantlab.returns import compute_log_returns, compute_simple_returns, compute_volatility_series
from quantlab.risk import (
    analyze_portfolio,
    compute_correlation_and_covariance,
    compute_risk_metrics,
)
from shared.ml.financial_models import run_financial_ml_benchmark
from shared.ml.lstm_experiment import run_lstm_experiment


def _make_sample_ohlcv_df(n: int = 260) -> pd.DataFrame:
    rng = np.random.default_rng(42)
    dates = pd.bdate_range("2024-01-02", periods=n)
    rets = rng.normal(0.0005, 0.012, size=n)
    close = 100.0 * np.cumprod(1.0 + rets)
    open_px = close * (1.0 + rng.normal(0.0, 0.002, size=n))
    high = np.maximum(close, open_px) * (1.0 + np.abs(rng.normal(0.003, 0.003, size=n)))
    low = np.minimum(close, open_px) * (1.0 - np.abs(rng.normal(0.003, 0.003, size=n)))
    vol = rng.integers(1_000_000, 5_000_000, size=n)
    return pd.DataFrame(
        {
            "date": dates.strftime("%Y-%m-%d"),
            "open": open_px,
            "high": high,
            "low": low,
            "close": close,
            "adj_close": close,
            "volume": vol,
        }
    )


def test_quant_returns_volatility_and_indicators():
    df = _make_sample_ohlcv_df(120)
    close = df["close"]
    s_ret = compute_simple_returns(close)
    l_ret = compute_log_returns(close)
    assert len(s_ret.dropna()) == 119
    assert np.allclose(np.log1p(s_ret.dropna()), l_ret.dropna(), atol=1e-10)

    vol = compute_volatility_series(s_ret, window=21, freq="1d")
    assert vol["annualization_periods"] == 252
    assert vol["historical_annualized_volatility"] > 0

    sma = compute_sma(close, 20)
    assert sma.iloc[:19].isna().all()
    assert pd.notna(sma.iloc[19])

    ema = compute_ema(close, 20)
    rsi = compute_rsi(close, 14)
    macd = compute_macd(close)
    bb = compute_bollinger_bands(close, 20)
    atr = compute_atr(df["high"], df["low"], close, 14)

    assert pd.notna(ema.iloc[-1])
    assert 0.0 <= float(rsi.dropna().iloc[-1]) <= 100.0
    assert {"macd", "macd_signal", "macd_hist"}.issubset(macd.columns)
    assert float(bb["bb_upper"].iloc[-1]) > float(bb["bb_lower"].iloc[-1])
    assert float(atr.dropna().iloc[-1]) > 0


def test_risk_correlation_portfolio_and_backtest():
    df1 = _make_sample_ohlcv_df(150)
    df2 = _make_sample_ohlcv_df(150)
    df2["close"] = df2["close"] * 1.05

    r1 = compute_simple_returns(df1["close"])
    r2 = compute_simple_returns(df2["close"])
    risk = compute_risk_metrics(r1)
    assert risk["sufficient_data"] is True
    assert risk["max_drawdown_pct"] <= 0.0

    corr = compute_correlation_and_covariance(pd.DataFrame({"A": r1, "B": r2}))
    assert corr["sufficient_data"] is True

    port = analyze_portfolio(pd.DataFrame({"A": r1, "B": r2}), {"A": 0.6, "B": 0.4})
    assert abs(sum(port["weights_normalized"].values()) - 1.0) < 1e-3

    bt_df = df1.rename(columns={"date": "observation_date", "close": "close_price"})
    bt = run_sma_crossover_backtest(bt_df, fast_window=10, slow_window=30, transaction_cost_bps=10.0, slippage_bps=5.0)
    assert bt.final_equity_net <= bt.final_equity_gross
    assert len(bt.equity_curve) == 150


def test_quant_ingestion_ml_lstm_and_api(api_client, db_session, tmp_path: Path):
    csv_path = tmp_path / "TEST_SPY.csv"
    df = _make_sample_ohlcv_df(260)
    df.to_csv(csv_path, index=False)

    accepted, rejected, issues = validate_ohlcv_dataframe(df)
    assert len(accepted) == 260
    assert len(rejected) == 0

    ing = ingest_ohlcv_csv(db_session, csv_path, symbol="SPY", name="SPDR S&P 500 ETF", is_benchmark=True)
    assert ing["status"] == "COMPLETED"
    assert ing["accepted_rows"] == 260

    # Idempotency check
    ing2 = ingest_ohlcv_csv(db_session, csv_path, symbol="SPY")
    assert ing2["status"] == "SKIPPED_ALREADY_INGESTED"

    # API routes
    r_inst = api_client.get("/api/v1/quant/instruments")
    assert r_inst.status_code == 200
    assert r_inst.json()[0]["symbol"] == "SPY"

    r_ret = api_client.get("/api/v1/quant/returns/SPY")
    assert r_ret.status_code == 200
    assert r_ret.json()["observations"] == 260

    r_ind = api_client.get("/api/v1/quant/indicators/SPY")
    assert r_ind.status_code == 200

    r_bt = api_client.post("/api/v1/quant/backtest", json={"symbol": "SPY", "fast_window": 10, "slow_window": 30})
    assert r_bt.status_code == 200

    r_fc = api_client.post("/api/v1/quant/forecast/SPY")
    assert r_fc.status_code == 200
    assert r_fc.json()["sufficient_data"] is True

    r_exp = api_client.get("/api/v1/experiments?domain=quant")
    assert r_exp.status_code == 200
    assert len(r_exp.json()) >= 1

    r_ds = api_client.get("/api/v1/data/datasets?domain=quant")
    assert r_ds.status_code == 200
    assert len(r_ds.json()) >= 1

    # AI Assistant QuantLab query
    r_ai = api_client.post("/ai/query", json={"question": "What are the returns and Sharpe for SPY?"})
    assert r_ai.status_code == 200
    assert r_ai.json()["tool_used"] == "get_instrument_returns"

    # PyTorch LSTM experiment
    ohlcv_df = df.rename(columns={"date": "observation_date", "close": "close_price"})
    ml_res = run_financial_ml_benchmark(ohlcv_df)
    assert ml_res["sufficient_data"] is True

    lstm_res = run_lstm_experiment(
        ohlcv_df,
        checkpoint_path=tmp_path / "spy_lstm.pt",
        seq_len=15,
        epochs=3,
    )
    assert lstm_res["sufficient_data"] is True
    assert (tmp_path / "spy_lstm.pt").exists()
