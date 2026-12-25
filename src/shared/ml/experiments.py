"""Experiment tracking, chronological splitting, and unified evaluation metrics."""

import hashlib
from pathlib import Path
from typing import Any, Dict, Optional

import numpy as np
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error
from sqlalchemy import select
from sqlalchemy.orm import Session

from shared.db_models import EvaluationResult, ModelArtifact, ModelExperiment


def compute_forecast_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, Optional[float]]:
    """Compute MAE, RMSE, MAPE, sMAPE, forecast bias, R2, and directional accuracy."""
    yt = np.asarray(y_true, dtype=float)
    yp = np.asarray(y_pred, dtype=float)
    mae = float(mean_absolute_error(yt, yp))
    rmse = float(root_mean_squared_error(yt, yp))
    bias = float(np.mean(yp - yt))

    nonzero = np.abs(yt) > 1e-9
    mape = float(np.mean(np.abs((yt[nonzero] - yp[nonzero]) / yt[nonzero])) * 100.0) if np.any(nonzero) else None

    denom = np.abs(yt) + np.abs(yp)
    smape_mask = denom > 1e-9
    smape = float(np.mean(2.0 * np.abs(yp[smape_mask] - yt[smape_mask]) / denom[smape_mask]) * 100.0) if np.any(smape_mask) else None

    r2 = float(r2_score(yt, yp)) if len(yt) >= 2 and np.var(yt) > 0 else None
    dir_acc = float(np.mean(np.sign(yt) == np.sign(yp)) * 100.0) if len(yt) > 0 else None

    return {
        "mae": round(mae, 6),
        "rmse": round(rmse, 6),
        "mape": round(mape, 4) if mape is not None else None,
        "smape": round(smape, 4) if smape is not None else None,
        "bias": round(bias, 6),
        "r2": round(r2, 4) if r2 is not None else None,
        "directional_accuracy_pct": round(dir_acc, 2) if dir_acc is not None else None,
    }


def register_experiment(
    db: Session,
    experiment_code: str,
    domain: str,
    target_variable: str,
    model_name: str,
    hyperparameters: Dict[str, Any],
    feature_config: Dict[str, Any],
    train_period: str,
    test_period: str,
    metrics: Dict[str, Any],
    baseline_comparison: Dict[str, Any],
    limitations: str,
    validation_period: Optional[str] = None,
    random_seed: int = 42,
    dataset_id: Optional[int] = None,
    artifact_path: Optional[Path] = None,
) -> ModelExperiment:
    """Persist an experiment, its evaluation metrics, and optional model artifact checksum."""
    existing = db.scalar(select(ModelExperiment).where(ModelExperiment.experiment_code == experiment_code))
    if existing is not None:
        return existing

    exp = ModelExperiment(
        experiment_code=experiment_code,
        domain=domain,
        dataset_id=dataset_id,
        target_variable=target_variable,
        feature_config_json=feature_config,
        model_name=model_name,
        hyperparameters_json=hyperparameters,
        train_period=train_period,
        validation_period=validation_period,
        test_period=test_period,
        random_seed=random_seed,
        baseline_comparison_json=baseline_comparison,
        limitations=limitations,
    )
    db.add(exp)
    db.flush()

    db.add(
        EvaluationResult(
            experiment_id=exp.id,
            split_name="test",
            metrics_json=metrics,
        )
    )

    if artifact_path is not None and artifact_path.exists():
        checksum = hashlib.sha256(artifact_path.read_bytes()).hexdigest()
        db.add(
            ModelArtifact(
                experiment_id=exp.id,
                artifact_type=artifact_path.suffix.lstrip(".") or "bin",
                artifact_path=str(artifact_path),
                checksum_sha256=checksum,
            )
        )

    db.commit()
    db.refresh(exp)
    return exp
