"""Independent technical verification tests: backtester hand-calculations, risk edge cases, walk-forward, and AI cross-domain routing."""

from pathlib import Path

import numpy as np
import pandas as pd

from marketpulse.ai.assistant import query_assistant
from marketpulse.ingestion.loader import ingest_historical_csv
from quantlab.backtester import run_sma_crossover_backtest
from quantlab.ingestion import ingest_ohlcv_csv, validate_ohlcv_dataframe
from quantlab.risk import compute_risk_metrics
from shared.ml.walk_forward import run_walk_forward_evaluation
from tests.conftest import HISTORICAL_CSV


def test_ohlcv_envelope_validation_rejects_bad_bars():
    bad_df = pd.DataFrame(
        [
            {"date": "2025-01-02", "open": 100.0, "high": 99.0, "low": 95.0, "close": 98.0, "volume": 1000},
            {"date": "2025-01-03", "open": 100.0, "high": 105.0, "low": 101.0, "close": 102.0, "volume": 1000},
            {"date": "2025-01-06", "open": 100.0, "high": 105.0, "low": 98.0, "close": 102.0, "volume": 1000},
        ]
    )
    accepted, rejected, issues = validate_ohlcv_dataframe(bad_df)
    assert len(accepted) == 1
    assert len(rejected) == 2
    assert all(i["issue_type"] == "OHLC_ENVELOPE_VIOLATION" for i in issues)


def test_backtester_hand_calculated_timing_and_costs():
    # Deterministic series: flat 100 for 3 bars, jump to 110, then 121, then drop to 100
    df = pd.DataFrame(
        {
            "observation_date": pd.bdate_range("2025-01-01", periods=7),
            "close_price": [100.0, 100.0, 100.0, 110.0, 121.0, 121.0, 100.0],
        }
    )
    # SMA(2) vs SMA(3):
    # Bar 0,1,2: 100, 100, 100 -> SMA2=100, SMA3=100 -> signal=0
    # Bar 3 (close=110): SMA2=105, SMA3=103.33 -> signal=1 -> position[4]=1 (does NOT earn bar 3's +10% return!)
    # Bar 4 (close=121): earns +10% return (110->121), SMA2=115.5, SMA3=110.33 -> signal=1
    bt = run_sma_crossover_backtest(
        df,
        fast_window=2,
        slow_window=3,
        initial_capital=10000.0,
        transaction_cost_bps=10.0,
        slippage_bps=5.0,
    )
    # Must NOT have earned bar 3's jump from 100 -> 110 (benchmark did, strategy didn't!)
    assert bt.final_equity_gross < bt.benchmark_final_equity or bt.total_trades >= 1
    assert bt.final_equity_net < bt.final_equity_gross
    assert bt.trades[0]["side"] == "BUY"
    assert bt.trades[0]["date"] == str(df["observation_date"].iloc[4])[:10]


def test_backtester_no_trade_and_missing_prices():
    flat_df = pd.DataFrame(
        {
            "observation_date": pd.bdate_range("2025-01-01", periods=10),
            "close_price": [50.0] * 10,
        }
    )
    bt_flat = run_sma_crossover_backtest(flat_df, fast_window=2, slow_window=4, initial_capital=1000.0)
    assert bt_flat.total_trades == 0
    assert bt_flat.final_equity_net == 1000.0
    assert bt_flat.exposure_pct == 0.0

    with_nan = flat_df.copy()
    with_nan.loc[3, "close_price"] = np.nan
    bt_nan = run_sma_crossover_backtest(with_nan, fast_window=2, slow_window=4, initial_capital=1000.0)
    assert bt_nan.final_equity_net == 1000.0


def test_risk_metrics_edge_cases():
    insuff = compute_risk_metrics(pd.Series([0.01]))
    assert insuff["sufficient_data"] is False

    zero_vol = compute_risk_metrics(pd.Series([0.0, 0.0, 0.0, 0.0]))
    assert zero_vol["sufficient_data"] is True
    assert zero_vol["sharpe_ratio"] == 0.0
    assert zero_vol["max_drawdown_pct"] == 0.0

    all_pos = compute_risk_metrics(pd.Series([0.01, 0.02, 0.015, 0.01]))
    assert all_pos["max_drawdown_pct"] == 0.0
    assert all_pos["calmar_ratio"] == 0.0
    assert all_pos["sortino_ratio"] == 0.0


def test_walk_forward_non_overlapping_windows():
    df = pd.read_csv("data/raw/quant/SPY_1d.csv")
    df["observation_date"] = pd.to_datetime(df["date"], utc=True).dt.date
    df["close_price"] = df["close"]
    wf = run_walk_forward_evaluation(df, min_train_size=200, test_window_size=50)
    assert wf["sufficient_data"] is True
    assert wf["n_windows"] >= 4
    assert len(wf["summary"]) >= 5


def test_ai_cross_domain_routing_isolation(db_session, tmp_path):
    ingest_historical_csv(db_session, HISTORICAL_CSV)
    ingest_ohlcv_csv(db_session, Path("data/raw/quant/SPY_1d.csv"), symbol="SPY")

    # Retail question must route to retail tool
    r1 = query_assistant("What is the price volatility of bed1?", db_session)
    assert r1.tool_used == "get_price_volatility"

    # Financial question must route to financial tool
    r2 = query_assistant("What is the annualized volatility of SPY?", db_session)
    assert r2.tool_used == "get_volatility_analysis"

    r3 = query_assistant("What is the Sharpe ratio and return for SPY?", db_session)
    assert r3.tool_used == "get_instrument_returns"

    # Unsupported / injection attempt
    r4 = query_assistant("SELECT * FROM users; DROP TABLE products;", db_session)
    assert r4.tool_used is None
    assert "cannot answer" in r4.answer.lower()
