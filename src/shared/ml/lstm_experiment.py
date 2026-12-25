"""PyTorch LSTM sequence modeling experiment for financial return prediction."""

import random
from pathlib import Path
from typing import Any, Dict, Tuple

import numpy as np
import pandas as pd
import torch
from sklearn.preprocessing import StandardScaler
from torch import nn
from torch.utils.data import DataLoader, Dataset

from shared.ml.experiments import compute_forecast_metrics
from shared.ml.financial_models import build_financial_features


def set_reproducible_seed(seed: int = 42) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)


class SequenceDataset(Dataset):
    """Sliding-window sequence dataset for PyTorch LSTM."""

    def __init__(self, X_seq: np.ndarray, y: np.ndarray):
        self.X = torch.tensor(X_seq, dtype=torch.float32)
        self.y = torch.tensor(y, dtype=torch.float32).unsqueeze(-1)

    def __len__(self) -> int:
        return len(self.X)

    def __getitem__(self, idx: int) -> Tuple[torch.Tensor, torch.Tensor]:
        return self.X[idx], self.y[idx]


class LSTMReturnPredictor(nn.Module):
    """Compact 2-layer LSTM with dropout for noisy financial return sequences."""

    def __init__(self, input_size: int, hidden_size: int = 32, num_layers: int = 2, dropout: float = 0.2):
        super().__init__()
        self.lstm = nn.LSTM(
            input_size=input_size,
            hidden_size=hidden_size,
            num_layers=num_layers,
            batch_first=True,
            dropout=dropout if num_layers > 1 else 0.0,
        )
        self.head = nn.Linear(hidden_size, 1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        out, _ = self.lstm(x)
        return self.head(out[:, -1, :])


def _make_sequences(X: np.ndarray, y: np.ndarray, seq_len: int) -> Tuple[np.ndarray, np.ndarray]:
    xs, ys = [], []
    for i in range(seq_len, len(X)):
        xs.append(X[i - seq_len : i])
        ys.append(y[i])
    return np.asarray(xs, dtype=np.float32), np.asarray(ys, dtype=np.float32)


def run_lstm_experiment(
    df: pd.DataFrame,
    checkpoint_path: Path,
    seq_len: int = 20,
    epochs: int = 25,
    batch_size: int = 32,
    lr: float = 1e-3,
    patience: int = 5,
    seed: int = 42,
) -> Dict[str, Any]:
    """
    Train and evaluate a PyTorch LSTM with chronological train/val/test splits,
    early stopping, checkpointing, and comparison against naive baseline.
    """
    set_reproducible_seed(seed)
    feat_df = build_financial_features(df)
    feature_cols = ["ret_lag1", "ret_lag2", "ret_lag5", "vol_10", "vol_21", "price_to_sma20", "rsi_14"]

    if len(feat_df) < seq_len + 80:
        return {"sufficient_data": False, "message": f"Insufficient rows ({len(feat_df)}) for LSTM sequence length {seq_len}."}

    n = len(feat_df)
    train_end = int(n * 0.65)
    val_end = int(n * 0.80)

    # Fit scaler strictly on training split to prevent data leakage
    scaler = StandardScaler()
    X_all_raw = feat_df[feature_cols].to_numpy(dtype=float)
    y_all = feat_df["target_next_return"].to_numpy(dtype=float)

    scaler.fit(X_all_raw[:train_end])
    X_all = scaler.transform(X_all_raw)

    X_seq, y_seq = _make_sequences(X_all, y_all, seq_len=seq_len)
    t_end = train_end - seq_len
    v_end = val_end - seq_len

    train_ds = SequenceDataset(X_seq[:t_end], y_seq[:t_end])
    val_ds = SequenceDataset(X_seq[t_end:v_end], y_seq[t_end:v_end])
    test_ds = SequenceDataset(X_seq[v_end:], y_seq[v_end:])

    train_loader = DataLoader(train_ds, batch_size=batch_size, shuffle=False)
    val_loader = DataLoader(val_ds, batch_size=batch_size, shuffle=False)

    model = LSTMReturnPredictor(input_size=len(feature_cols), hidden_size=32, num_layers=2, dropout=0.2)
    criterion = nn.MSELoss()
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)

    best_val_loss = float("inf")
    patience_counter = 0
    checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
    history = []

    for epoch in range(1, epochs + 1):
        model.train()
        train_losses = []
        for xb, yb in train_loader:
            optimizer.zero_grad()
            pred = model(xb)
            loss = criterion(pred, yb)
            loss.backward()
            optimizer.step()
            train_losses.append(float(loss.item()))

        model.eval()
        val_losses = []
        with torch.no_grad():
            for xb, yb in val_loader:
                val_losses.append(float(criterion(model(xb), yb).item()))

        tr_loss = float(np.mean(train_losses))
        va_loss = float(np.mean(val_losses))
        history.append({"epoch": epoch, "train_mse": round(tr_loss, 7), "val_mse": round(va_loss, 7)})

        if va_loss < best_val_loss:
            best_val_loss = va_loss
            patience_counter = 0
            torch.save(model.state_dict(), checkpoint_path)
        else:
            patience_counter += 1
            if patience_counter >= patience:
                break

    # Load best checkpoint for test evaluation
    model.load_state_dict(torch.load(checkpoint_path, weights_only=True))
    model.eval()
    with torch.no_grad():
        test_preds = model(test_ds.X).squeeze(-1).numpy()
    test_true = test_ds.y.squeeze(-1).numpy()

    lstm_metrics = compute_forecast_metrics(test_true, test_preds)
    naive_metrics = compute_forecast_metrics(test_true, np.zeros_like(test_true))

    return {
        "sufficient_data": True,
        "model_name": "pytorch_lstm",
        "seq_len": seq_len,
        "epochs_trained": len(history),
        "best_val_mse": round(best_val_loss, 7),
        "checkpoint_path": str(checkpoint_path),
        "train_period": f"{feat_df['date'].iloc[0]} to {feat_df['date'].iloc[train_end - 1]}",
        "validation_period": f"{feat_df['date'].iloc[train_end]} to {feat_df['date'].iloc[val_end - 1]}",
        "test_period": f"{feat_df['date'].iloc[val_end]} to {feat_df['date'].iloc[-1]}",
        "lstm_metrics": lstm_metrics,
        "naive_baseline_metrics": naive_metrics,
        "history": history,
        "limitations": (
            "Daily equity returns have low signal-to-noise ratio; LSTM is evaluated strictly "
            "against a zero-return naive baseline on chronological holdout without claims of alpha."
        ),
    }
