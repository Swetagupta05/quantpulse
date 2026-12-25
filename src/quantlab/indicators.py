"""Look-ahead-free technical indicators for financial time series."""

import numpy as np
import pandas as pd


def compute_sma(prices: pd.Series, window: int = 20) -> pd.Series:
    """Simple Moving Average with strict warm-up period."""
    return prices.astype(float).rolling(window=window, min_periods=window).mean()


def compute_ema(prices: pd.Series, span: int = 20) -> pd.Series:
    """Exponential Moving Average."""
    return prices.astype(float).ewm(span=span, adjust=False, min_periods=span).mean()


def compute_rsi(prices: pd.Series, period: int = 14) -> pd.Series:
    """Wilder-style Relative Strength Index (0-100)."""
    delta = prices.astype(float).diff()
    gain = delta.clip(lower=0.0)
    loss = -delta.clip(upper=0.0)
    avg_gain = gain.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0.0, np.nan)
    rsi = 100.0 - (100.0 / (1.0 + rs))
    return rsi.where(avg_loss != 0.0, 100.0)


def compute_macd(
    prices: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9
) -> pd.DataFrame:
    """MACD line, signal line, and histogram."""
    ema_fast = compute_ema(prices, span=fast)
    ema_slow = compute_ema(prices, span=slow)
    macd_line = ema_fast - ema_slow
    signal_line = macd_line.ewm(span=signal, adjust=False, min_periods=signal).mean()
    hist = macd_line - signal_line
    return pd.DataFrame({"macd": macd_line, "macd_signal": signal_line, "macd_hist": hist})


def compute_bollinger_bands(
    prices: pd.Series, window: int = 20, num_std: float = 2.0
) -> pd.DataFrame:
    """Bollinger Bands (middle SMA, upper, lower)."""
    mid = compute_sma(prices, window=window)
    std = prices.astype(float).rolling(window=window, min_periods=window).std()
    return pd.DataFrame(
        {"bb_mid": mid, "bb_upper": mid + num_std * std, "bb_lower": mid - num_std * std}
    )


def compute_atr(
    high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14
) -> pd.Series:
    """Average True Range from OHLC data."""
    prev_close = close.astype(float).shift(1)
    tr1 = high.astype(float) - low.astype(float)
    tr2 = (high.astype(float) - prev_close).abs()
    tr3 = (low.astype(float) - prev_close).abs()
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    return tr.rolling(window=period, min_periods=period).mean()
