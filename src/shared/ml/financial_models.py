"""Financial time-series feature engineering and tabular ML model comparison (Scikit-learn, Statsmodels, XGBoost)."""

from typing import Any, Dict, List

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from statsmodels.tsa.arima.model import ARIMA
from xgboost import XGBRegressor

from quantlab.indicators import compute_rsi, compute_sma
from quantlab.returns import compute_simple_returns
from shared.ml.experiments import compute_forecast_metrics


def build_financial_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Build strictly causal (lagged) features for predicting next-day simple return:
      target = return_{t+1}
    """
    work = df.sort_values("observation_date").reset_index(drop=True).copy()
    close = work["close_price"].astype(float)
    ret = compute_simple_returns(close)

    feat = pd.DataFrame(index=work.index)
    feat["date"] = work["observation_date"]
    feat["ret_lag1"] = ret
    feat["ret_lag2"] = ret.shift(1)
    feat["ret_lag5"] = ret.shift(4)
    feat["vol_10"] = ret.rolling(10).std()
    feat["vol_21"] = ret.rolling(21).std()
    sma_20 = compute_sma(close, 20)
    feat["price_to_sma20"] = (close / sma_20) - 1.0
    feat["rsi_14"] = compute_rsi(close, 14) / 100.0
    feat["target_next_return"] = ret.shift(-1)

    return feat.dropna().reset_index(drop=True)


def run_financial_ml_benchmark(
    df: pd.DataFrame,
    test_ratio: float = 0.2,
    random_seed: int = 42,
) -> Dict[str, Any]:
    """Compare Naive, Ridge, RandomForest, XGBoost, and ARIMA on chronological holdout."""
    feat_df = build_financial_features(df)
    n = len(feat_df)
    if n < 60:
        return {"sufficient_data": False, "message": f"Only {n} feature rows; need >= 60."}

    feature_cols = ["ret_lag1", "ret_lag2", "ret_lag5", "vol_10", "vol_21", "price_to_sma20", "rsi_14"]
    split_idx = int(n * (1.0 - test_ratio))
    train = feat_df.iloc[:split_idx]
    test = feat_df.iloc[split_idx:]

    X_train = train[feature_cols].to_numpy(dtype=float)
    y_train = train["target_next_return"].to_numpy(dtype=float)
    X_test = test[feature_cols].to_numpy(dtype=float)
    y_test = test["target_next_return"].to_numpy(dtype=float)

    results: List[Dict[str, Any]] = []

    # 1. Naive Zero-Return Baseline
    zero_preds = np.zeros_like(y_test)
    results.append({"model_name": "naive_zero_return", "metrics": compute_forecast_metrics(y_test, zero_preds), "feature_importance": {}})

    # 2. Ridge Regression Pipeline
    ridge = Pipeline([("scaler", StandardScaler()), ("model", Ridge(alpha=1.0))])
    ridge.fit(X_train, y_train)
    ridge_preds = ridge.predict(X_test)
    results.append({"model_name": "ridge_regression", "metrics": compute_forecast_metrics(y_test, ridge_preds), "feature_importance": {}})

    # 3. Random Forest
    rf = RandomForestRegressor(n_estimators=100, max_depth=4, random_state=random_seed, n_jobs=-1)
    rf.fit(X_train, y_train)
    rf_preds = rf.predict(X_test)
    rf_imp = {c: round(float(v), 4) for c, v in zip(feature_cols, rf.feature_importances_)}
    results.append({"model_name": "random_forest", "metrics": compute_forecast_metrics(y_test, rf_preds), "feature_importance": rf_imp})

    # 4. XGBoost
    xgb = XGBRegressor(
        n_estimators=100,
        max_depth=3,
        learning_rate=0.05,
        subsample=0.8,
        random_state=random_seed,
        verbosity=0,
    )
    xgb.fit(X_train, y_train)
    xgb_preds = xgb.predict(X_test)
    xgb_imp = {c: round(float(v), 4) for c, v in zip(feature_cols, xgb.feature_importances_)}
    results.append({"model_name": "xgboost_regressor", "metrics": compute_forecast_metrics(y_test, xgb_preds), "feature_importance": xgb_imp})

    # 5. ARIMA(1,0,0) on training returns
    try:
        arima_fit = ARIMA(y_train, order=(1, 0, 0)).fit()
        arima_preds = np.asarray(arima_fit.forecast(steps=len(y_test)), dtype=float)
        results.append({"model_name": "arima_1_0_0", "metrics": compute_forecast_metrics(y_test, arima_preds), "feature_importance": {}})
    except Exception:
        pass

    results_sorted = sorted(results, key=lambda r: r["metrics"]["rmse"])
    return {
        "sufficient_data": True,
        "train_period": f"{train['date'].iloc[0]} to {train['date'].iloc[-1]}",
        "test_period": f"{test['date'].iloc[0]} to {test['date'].iloc[-1]}",
        "train_size": len(train),
        "test_size": len(test),
        "feature_cols": feature_cols,
        "best_model": results_sorted[0]["model_name"],
        "models": results_sorted,
    }
