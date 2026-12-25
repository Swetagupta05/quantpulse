"""Reusable expanding-window walk-forward evaluation for financial time-series models."""

from typing import Any, Dict, List

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from statsmodels.tsa.arima.model import ARIMA
from xgboost import XGBRegressor

from shared.ml.experiments import compute_forecast_metrics
from shared.ml.financial_models import build_financial_features


def run_walk_forward_evaluation(
    df: pd.DataFrame,
    min_train_size: int = 200,
    test_window_size: int = 50,
    random_seed: int = 42,
) -> Dict[str, Any]:
    """
    Evaluate all financial models across non-overlapping chronological expanding windows.
    Preprocessing (StandardScaler) is fit strictly on each window's training slice.
    """
    feat_df = build_financial_features(df)
    n = len(feat_df)
    if n < min_train_size + test_window_size:
        return {
            "sufficient_data": False,
            "message": f"Only {n} feature rows; need >= {min_train_size + test_window_size}.",
        }

    feature_cols = ["ret_lag1", "ret_lag2", "ret_lag5", "vol_10", "vol_21", "price_to_sma20", "rsi_14"]
    windows: List[Dict[str, Any]] = []
    model_scores: Dict[str, List[Dict[str, float]]] = {}

    start = min_train_size
    window_id = 1
    while start + test_window_size <= n:
        end = start + test_window_size
        train = feat_df.iloc[:start]
        test = feat_df.iloc[start:end]

        X_train = train[feature_cols].to_numpy(dtype=float)
        y_train = train["target_next_return"].to_numpy(dtype=float)
        X_test = test[feature_cols].to_numpy(dtype=float)
        y_test = test["target_next_return"].to_numpy(dtype=float)

        preds_map: Dict[str, np.ndarray] = {
            "naive_zero_return": np.zeros_like(y_test),
            "naive_last_return": np.full_like(y_test, float(y_train[-1])),
        }

        ridge = Pipeline([("scaler", StandardScaler()), ("model", Ridge(alpha=1.0))])
        ridge.fit(X_train, y_train)
        preds_map["ridge_regression"] = ridge.predict(X_test)

        rf = RandomForestRegressor(n_estimators=100, max_depth=4, random_state=random_seed, n_jobs=-1)
        rf.fit(X_train, y_train)
        preds_map["random_forest"] = rf.predict(X_test)

        xgb = XGBRegressor(
            n_estimators=100,
            max_depth=3,
            learning_rate=0.05,
            subsample=0.8,
            random_state=random_seed,
            verbosity=0,
        )
        xgb.fit(X_train, y_train)
        preds_map["xgboost_regressor"] = xgb.predict(X_test)

        try:
            arima_fit = ARIMA(y_train, order=(1, 0, 0)).fit()
            preds_map["arima_1_0_0"] = np.asarray(arima_fit.forecast(steps=len(y_test)), dtype=float)
        except Exception:
            pass

        win_metrics: Dict[str, Any] = {}
        for m_name, preds in preds_map.items():
            m = compute_forecast_metrics(y_test, preds)
            win_metrics[m_name] = m
            model_scores.setdefault(m_name, []).append(
                {
                    "mae": float(m["mae"]),
                    "rmse": float(m["rmse"]),
                    "directional_accuracy_pct": float(m["directional_accuracy_pct"] or 0.0),
                }
            )

        windows.append(
            {
                "window_id": window_id,
                "train_period": f"{train['date'].iloc[0]} to {train['date'].iloc[-1]}",
                "test_period": f"{test['date'].iloc[0]} to {test['date'].iloc[-1]}",
                "train_size": len(train),
                "test_size": len(test),
                "metrics": win_metrics,
            }
        )
        start = end
        window_id += 1

    summary: List[Dict[str, Any]] = []
    for m_name, rows in model_scores.items():
        maes = np.array([r["mae"] for r in rows], dtype=float)
        rmses = np.array([r["rmse"] for r in rows], dtype=float)
        dirs = np.array([r["directional_accuracy_pct"] for r in rows], dtype=float)
        summary.append(
            {
                "model_name": m_name,
                "n_windows": len(rows),
                "rmse_mean": round(float(np.mean(rmses)), 6),
                "rmse_median": round(float(np.median(rmses)), 6),
                "rmse_std": round(float(np.std(rmses, ddof=1)) if len(rmses) > 1 else 0.0, 6),
                "mae_mean": round(float(np.mean(maes)), 6),
                "mae_median": round(float(np.median(maes)), 6),
                "dir_acc_mean_pct": round(float(np.mean(dirs)), 2),
                "dir_acc_median_pct": round(float(np.median(dirs)), 2),
            }
        )

    summary_sorted = sorted(summary, key=lambda x: x["rmse_mean"])
    return {
        "sufficient_data": True,
        "n_windows": len(windows),
        "min_train_size": min_train_size,
        "test_window_size": test_window_size,
        "feature_cols": feature_cols,
        "summary": summary_sorted,
        "windows": windows,
    }
