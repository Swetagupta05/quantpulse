"""Workspace 2: QuantLab (11-Page Financial Quantitative Research Interface)."""

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from sqlalchemy import select

from quantlab.ai_tools import _load_instrument_df
from quantlab.backtester import run_sma_crossover_backtest
from quantlab.db_models import BacktestRun, Instrument
from quantlab.indicators import (
    compute_atr,
    compute_bollinger_bands,
    compute_ema,
    compute_macd,
    compute_rsi,
    compute_sma,
)
from quantlab.returns import compute_log_returns, compute_simple_returns, compute_volatility_series
from quantlab.risk import analyze_portfolio, compute_correlation_and_covariance, compute_risk_metrics
from shared.db_models import EvaluationResult, ModelExperiment
from shared.ml.financial_models import run_financial_ml_benchmark

QUANT_PAGES = [
    "1. Financial Overview",
    "2. Instrument Explorer",
    "3. Returns Analysis",
    "4. Volatility Analysis",
    "5. Technical Indicators",
    "6. Correlation & Covariance",
    "7. Portfolio Analytics",
    "8. Forecasting Laboratory",
    "9. Strategy Backtesting",
    "10. Risk Analytics",
    "11. Experiment Results",
]


def render_quantlab_workspace(SessionLocal) -> None:
    page = st.sidebar.radio("QuantLab Navigation", QUANT_PAGES)

    with SessionLocal() as db:
        insts = db.scalars(select(Instrument).order_by(Instrument.symbol)).all()

    if not insts:
        st.warning("No financial instruments ingested yet. Ingest OHLCV CSVs or use POST /api/v1/quant/ingest.")
        return

    symbols = [i.symbol for i in insts]
    sel_symbol = st.sidebar.selectbox("Active Instrument", symbols)

    with SessionLocal() as db:
        _, df = _load_instrument_df(db, sel_symbol)

    if df.empty:
        st.warning(f"No OHLCV observations found for {sel_symbol}.")
        return

    df["observation_date"] = pd.to_datetime(df["observation_date"])
    s_ret = compute_simple_returns(df["close_price"])
    l_ret = compute_log_returns(df["close_price"])
    risk = compute_risk_metrics(s_ret)

    if page == "1. Financial Overview":
        st.title("QuantLab — Financial Overview")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Instruments", len(symbols))
        c2.metric(f"{sel_symbol} Latest Close", f"{df['close_price'].iloc[-1]:.2f}")
        c3.metric("Cumulative Return", f"{risk.get('cumulative_return_pct', 0)}%")
        c4.metric("Sharpe Ratio", f"{risk.get('sharpe_ratio', 0)}")
        fig = px.line(df, x="observation_date", y="close_price", title=f"{sel_symbol} Historical Close Price")
        st.plotly_chart(fig, use_container_width=True)

    elif page == "2. Instrument Explorer":
        st.title(f"Instrument Explorer — {sel_symbol}")
        fig = go.Figure(
            data=[
                go.Candlestick(
                    x=df["observation_date"],
                    open=df["open_price"],
                    high=df["high_price"],
                    low=df["low_price"],
                    close=df["close_price"],
                )
            ]
        )
        fig.update_layout(title=f"{sel_symbol} OHLC Candlestick")
        st.plotly_chart(fig, use_container_width=True)
        st.dataframe(df.tail(50), use_container_width=True)

    elif page == "3. Returns Analysis":
        st.title(f"Returns Analysis — {sel_symbol}")
        ret_df = pd.DataFrame({"date": df["observation_date"], "simple_return": s_ret, "log_return": l_ret}).dropna()
        c1, c2 = st.columns(2)
        c1.plotly_chart(px.histogram(ret_df, x="simple_return", nbins=40, title="Simple Return Distribution"), use_container_width=True)
        c2.plotly_chart(px.line(ret_df, x="date", y="log_return", title="Daily Log Returns"), use_container_width=True)

    elif page == "4. Volatility Analysis":
        st.title(f"Volatility Analysis — {sel_symbol}")
        win = st.slider("Rolling Window (Trading Days)", 5, 63, 21)
        vol = compute_volatility_series(s_ret, window=win, freq="1d")
        c1, c2 = st.columns(2)
        c1.metric("Historical Annualized Vol", f"{(vol['historical_annualized_volatility'] or 0) * 100:.2f}%")
        c2.metric(f"Latest {win}d Rolling Vol", f"{(vol['latest_rolling_volatility'] or 0) * 100:.2f}%")
        v_df = pd.DataFrame({"date": df["observation_date"], "rolling_vol": vol["rolling_series"]}).dropna()
        st.plotly_chart(px.line(v_df, x="date", y="rolling_vol", title="Rolling Annualized Volatility"), use_container_width=True)

    elif page == "5. Technical Indicators":
        st.title(f"Technical Indicators — {sel_symbol}")
        ind_df = df.copy()
        ind_df["SMA_20"] = compute_sma(df["close_price"], 20)
        ind_df["EMA_20"] = compute_ema(df["close_price"], 20)
        ind_df["RSI_14"] = compute_rsi(df["close_price"], 14)
        bb = compute_bollinger_bands(df["close_price"])
        macd = compute_macd(df["close_price"])
        ind_df["ATR_14"] = compute_atr(df["high_price"], df["low_price"], df["close_price"], 14)
        ind_df = pd.concat([ind_df, bb, macd], axis=1)
        st.plotly_chart(px.line(ind_df, x="observation_date", y=["close_price", "SMA_20", "bb_upper", "bb_lower"], title="Price, SMA(20) & Bollinger Bands"), use_container_width=True)
        st.plotly_chart(px.line(ind_df, x="observation_date", y="RSI_14", title="RSI (14)"), use_container_width=True)

    elif page == "6. Correlation & Covariance":
        st.title("Cross-Asset Correlation & Covariance")
        series_map = {}
        with SessionLocal() as db:
            for sym in symbols:
                _, s_df = _load_instrument_df(db, sym)
                if not s_df.empty:
                    series_map[sym] = compute_simple_returns(s_df.set_index("observation_date")["close_price"])
        if len(series_map) >= 2:
            res = compute_correlation_and_covariance(pd.DataFrame(series_map))
            if res.get("sufficient_data"):
                corr_df = pd.DataFrame(res["correlation_matrix"])
                st.plotly_chart(px.imshow(corr_df, text_auto=True, title="Return Correlation Matrix"), use_container_width=True)
                st.subheader("Annualized Covariance Matrix")
                st.dataframe(pd.DataFrame(res["annualized_covariance_matrix"]), use_container_width=True)
        else:
            st.info("Need at least 2 instruments for correlation analysis.")

    elif page == "7. Portfolio Analytics":
        st.title("Portfolio Analytics")
        series_map = {}
        with SessionLocal() as db:
            for sym in symbols:
                _, s_df = _load_instrument_df(db, sym)
                if not s_df.empty:
                    series_map[sym] = compute_simple_returns(s_df.set_index("observation_date")["close_price"])
        weights = {sym: st.slider(f"Weight: {sym}", 0.0, 1.0, round(1.0 / len(series_map), 2)) for sym in series_map}
        if sum(weights.values()) > 0:
            port = analyze_portfolio(pd.DataFrame(series_map), weights)
            st.json(port)

    elif page == "8. Forecasting Laboratory":
        st.title(f"Financial Forecasting Laboratory — {sel_symbol}")
        res = run_financial_ml_benchmark(df)
        if not res.get("sufficient_data"):
            st.warning(res.get("message"))
        else:
            st.success(f"Best Model (RMSE): {res['best_model']}")
            rows = [{"model": m["model_name"], **m["metrics"]} for m in res["models"]]
            st.dataframe(pd.DataFrame(rows), use_container_width=True)

    elif page == "9. Strategy Backtesting":
        st.title(f"Strategy Backtesting — {sel_symbol}")
        c1, c2, c3, c4 = st.columns(4)
        fast_w = c1.number_input("Fast SMA", 5, 50, 20)
        slow_w = c2.number_input("Slow SMA", 20, 200, 50)
        cost_bps = c3.number_input("Cost (bps)", 0.0, 100.0, 10.0)
        slip_bps = c4.number_input("Slippage (bps)", 0.0, 100.0, 5.0)
        bt = run_sma_crossover_backtest(df, fast_window=int(fast_w), slow_window=int(slow_w), transaction_cost_bps=cost_bps, slippage_bps=slip_bps)
        k1, k2, k3 = st.columns(3)
        k1.metric("Net Final Equity", f"${bt.final_equity_net:,.2f}")
        k2.metric("Benchmark (Buy & Hold)", f"${bt.benchmark_final_equity:,.2f}")
        k3.metric("Total Trades", bt.total_trades)
        curve_df = pd.DataFrame(bt.equity_curve)
        st.plotly_chart(px.line(curve_df, x="date", y=["net_equity", "gross_equity", "benchmark_equity"], title="Equity Curve (Net vs Gross vs Benchmark)"), use_container_width=True)
        st.caption(bt.execution_assumptions)

    elif page == "10. Risk Analytics":
        st.title(f"Risk Analytics — {sel_symbol}")
        st.json(risk)

    elif page == "11. Experiment Results":
        st.title("QuantLab Saved Experiments & Backtests")
        with SessionLocal() as db:
            exps = db.scalars(select(ModelExperiment).where(ModelExperiment.domain == "quant")).all()
            bts = db.scalars(select(BacktestRun).order_by(BacktestRun.created_at.desc()).limit(20)).all()
            evals = {e.experiment_id: e.metrics_json for e in db.scalars(select(EvaluationResult)).all()}
        if exps:
            st.dataframe(pd.DataFrame([{"code": e.experiment_code, "model": e.model_name, "test_period": e.test_period, **evals.get(e.id, {})} for e in exps]), use_container_width=True)
        if bts:
            st.dataframe(pd.DataFrame([{"id": b.id, "start": b.start_date, "end": b.end_date, "metrics": b.metrics_json} for b in bts]), use_container_width=True)
