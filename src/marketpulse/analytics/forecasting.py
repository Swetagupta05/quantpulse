"""Chronological demand forecasting and baseline comparison."""

from dataclasses import dataclass, field
from typing import Dict, List, Optional

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, root_mean_squared_error
from statsmodels.tsa.holtwinters import SimpleExpSmoothing


@dataclass
class ForecastModelEvaluation:
    model_name: str
    train_size: int
    test_size: int
    mae: float
    rmse: float
    mape: Optional[float]
    baseline_improvement_pct: float
    predictions: List[float]
    actuals: List[float]
    dates: List[str]
    config: Dict[str, object] = field(default_factory=dict)


def _safe_mape(y_true: np.ndarray, y_pred: np.ndarray) -> Optional[float]:
    mask = y_true > 0
    if not np.any(mask):
        return None
    return round(float(np.mean(np.abs((y_true[mask] - y_pred[mask]) / y_true[mask])) * 100.0), 2)


def evaluate_demand_forecasts(
    df: pd.DataFrame,
    date_col: str = "observation_date",
    qty_col: str = "qty",
    price_col: str = "unit_price",
    test_ratio: float = 0.25,
    min_observations: int = 8,
) -> Dict[str, object]:
    """
    Compare Naive, Moving Average, Exponential Smoothing, and Ridge Regression
    using strict chronological train/test splits.
    """
    if df.empty or date_col not in df.columns or qty_col not in df.columns:
        return {"sufficient_data": False, "message": "Missing required forecast columns.", "models": []}

    work = df.sort_values(date_col).reset_index(drop=True).copy()
    n = len(work)
    if n < min_observations:
        return {
            "sufficient_data": False,
            "message": f"Only {n} observations available; need at least {min_observations} for chronological split.",
            "models": [],
        }

    test_size = max(2, int(round(n * test_ratio)))
    train_size = n - test_size
    if train_size < 4:
        return {
            "sufficient_data": False,
            "message": "Training split too small (<4 observations).",
            "models": [],
        }

    train_df = work.iloc[:train_size].copy()
    test_df = work.iloc[train_size:].copy()

    y_train = train_df[qty_col].astype(float).to_numpy()
    y_test = test_df[qty_col].astype(float).to_numpy()
    test_dates = [str(d)[:10] for d in test_df[date_col].tolist()]

    # 1. Naive Baseline (last observed training value, or rolling 1-step)
    naive_preds = np.full(shape=test_size, fill_value=float(y_train[-1]), dtype=float)
    naive_mae = float(mean_absolute_error(y_test, naive_preds))

    results: List[ForecastModelEvaluation] = []

    def _record(name: str, preds: np.ndarray, cfg: Dict[str, object]) -> None:
        mae = float(mean_absolute_error(y_test, preds))
        rmse = float(root_mean_squared_error(y_test, preds))
        mape = _safe_mape(y_test, preds)
        imp = ((naive_mae - mae) / naive_mae * 100.0) if naive_mae > 0 else 0.0
        results.append(
            ForecastModelEvaluation(
                model_name=name,
                train_size=train_size,
                test_size=test_size,
                mae=round(mae, 3),
                rmse=round(rmse, 3),
                mape=mape,
                baseline_improvement_pct=round(imp, 2),
                predictions=[round(float(x), 2) for x in preds],
                actuals=[round(float(x), 2) for x in y_test],
                dates=test_dates,
                config=cfg,
            )
        )

    _record("naive_baseline", naive_preds, {"strategy": "last_train_value"})

    # 2. Moving Average (window=3)
    ma_val = float(np.mean(y_train[-min(3, len(y_train)):]))
    ma_preds = np.full(shape=test_size, fill_value=ma_val, dtype=float)
    _record("moving_average_3", ma_preds, {"window": 3})

    # 3. Exponential Smoothing
    try:
        ses_fit = SimpleExpSmoothing(y_train, initialization_method="estimated").fit(optimized=True)
        ses_preds = np.maximum(0.0, np.asarray(ses_fit.forecast(test_size), dtype=float))
        alpha = float(ses_fit.params.get("smoothing_level", 0.5))
        _record("exponential_smoothing", ses_preds, {"smoothing_level": round(alpha, 4)})
    except Exception:
        pass

    # 4. Ridge Regression on time index + unit_price (if available)
    work["time_idx"] = np.arange(n, dtype=float)
    feature_cols = ["time_idx"]
    if price_col in work.columns and work[price_col].notna().all():
        feature_cols.append(price_col)

    X_train = work.iloc[:train_size][feature_cols].astype(float).to_numpy()
    X_test = work.iloc[train_size:][feature_cols].astype(float).to_numpy()
    reg = Ridge(alpha=1.0)
    reg.fit(X_train, y_train)
    reg_preds = np.maximum(0.0, reg.predict(X_test))
    _record("ridge_regression", reg_preds, {"features": feature_cols, "alpha": 1.0})

    results_sorted = sorted(results, key=lambda r: r.mae)
    return {
        "sufficient_data": True,
        "best_model": results_sorted[0].model_name,
        "models": results_sorted,
        "note": "Evaluated on chronological holdout split without data leakage.",
    }
