# Experiment Registry

All ML and deep-learning experiments are persisted in PostgreSQL (`model_experiments`, `evaluation_results`, `model_artifacts`) via `src/shared/ml/experiments.py`.

Each experiment records:
- `experiment_code`, `domain` (`retail` | `quant`), `target_variable`
- `model_name`, `hyperparameters_json`, `feature_config_json`
- `train_period`, `validation_period`, `test_period`, `random_seed`
- `metrics_json` (MAE, RMSE, MAPE, sMAPE, bias, R², directional accuracy)
- `baseline_comparison_json`, `limitations`, and SHA-256 artifact checksums.
