# Reproducibility Guide

1. **Deterministic Seeds**: `random.seed(42)`, `np.random.seed(42)`, and `torch.manual_seed(42)` are enforced in `src/shared/ml/lstm_experiment.py` and `src/shared/ml/financial_models.py`.
2. **Leakage Prevention**: Scalers (`StandardScaler`) are fit exclusively on the chronological training split; all financial features are strictly lagged.
3. **Artifact Checksums**: PyTorch model checkpoints (`.pt`) are hashed with SHA-256 and stored in `model_artifacts`.
4. **Dataset Provenance**: Every raw CSV is hashed (SHA-256) and registered in `datasets` and `ingestion_runs`.
