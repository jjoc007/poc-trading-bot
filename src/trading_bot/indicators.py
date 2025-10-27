"""Technical indicators implementation."""

import numpy as np
import pandas as pd


def ema(data: pd.Series, period: int) -> pd.Series:
    """
    Calculate Exponential Moving Average.

    Args:
        data: Price series
        period: EMA period

    Returns:
        EMA series
    """
    return data.ewm(span=period, adjust=False).mean()


def rsi(data: pd.Series, period: int = 14) -> pd.Series:
    """
    Calculate Relative Strength Index.

    Args:
        data: Price series
        period: RSI period

    Returns:
        RSI series (0-100)
    """
    delta = data.diff()

    gain = delta.where(delta > 0, 0.0)
    loss = -delta.where(delta < 0, 0.0)

    avg_gain = gain.ewm(span=period, adjust=False).mean()
    avg_loss = loss.ewm(span=period, adjust=False).mean()

    rs = avg_gain / avg_loss
    rsi_values = 100 - (100 / (1 + rs))

    return rsi_values


def atr(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> pd.Series:
    """
    Calculate Average True Range.

    Args:
        high: High prices
        low: Low prices
        close: Close prices
        period: ATR period

    Returns:
        ATR series
    """
    # True Range components
    tr1 = high - low
    tr2 = abs(high - close.shift(1))
    tr3 = abs(low - close.shift(1))

    # True Range is the max of the three
    tr = pd.DataFrame({"tr1": tr1, "tr2": tr2, "tr3": tr3}).max(axis=1)

    # ATR is the EMA of True Range
    atr_values = tr.ewm(span=period, adjust=False).mean()

    return atr_values


def sma(data: pd.Series, period: int) -> pd.Series:
    """
    Calculate Simple Moving Average.

    Args:
        data: Price series
        period: SMA period

    Returns:
        SMA series
    """
    return data.rolling(window=period).mean()


def bollinger_bands(
    data: pd.Series, period: int = 20, std_dev: float = 2.0
) -> tuple[pd.Series, pd.Series, pd.Series]:
    """
    Calculate Bollinger Bands.

    Args:
        data: Price series
        period: Period for moving average
        std_dev: Number of standard deviations

    Returns:
        Tuple of (upper_band, middle_band, lower_band)
    """
    middle = sma(data, period)
    std = data.rolling(window=period).std()

    upper = middle + (std * std_dev)
    lower = middle - (std * std_dev)

    return upper, middle, lower


def macd(
    data: pd.Series, fast_period: int = 12, slow_period: int = 26, signal_period: int = 9
) -> tuple[pd.Series, pd.Series, pd.Series]:
    """
    Calculate MACD (Moving Average Convergence Divergence).

    Args:
        data: Price series
        fast_period: Fast EMA period
        slow_period: Slow EMA period
        signal_period: Signal line period

    Returns:
        Tuple of (macd_line, signal_line, histogram)
    """
    fast_ema = ema(data, fast_period)
    slow_ema = ema(data, slow_period)

    macd_line = fast_ema - slow_ema
    signal_line = ema(macd_line, signal_period)
    histogram = macd_line - signal_line

    return macd_line, signal_line, histogram


def add_indicators(
    df: pd.DataFrame,
    ema_fast: int = 20,
    ema_slow: int = 50,
    rsi_period: int = 14,
    atr_period: int = 14,
) -> pd.DataFrame:
    """
    Add all indicators to dataframe.

    Args:
        df: OHLCV dataframe
        ema_fast: Fast EMA period
        ema_slow: Slow EMA period
        rsi_period: RSI period
        atr_period: ATR period

    Returns:
        DataFrame with indicators added
    """
    df = df.copy()

    # EMAs
    df["ema_fast"] = ema(df["close"], ema_fast)
    df["ema_slow"] = ema(df["close"], ema_slow)

    # RSI
    df["rsi"] = rsi(df["close"], rsi_period)

    # ATR
    df["atr"] = atr(df["high"], df["low"], df["close"], atr_period)

    return df


def get_trend(ema_fast_val: float, ema_slow_val: float) -> str:
    """
    Determine trend based on EMA crossover.

    Args:
        ema_fast_val: Fast EMA value
        ema_slow_val: Slow EMA value

    Returns:
        'bullish', 'bearish', or 'neutral'
    """
    if pd.isna(ema_fast_val) or pd.isna(ema_slow_val):
        return "neutral"

    if ema_fast_val > ema_slow_val:
        return "bullish"
    elif ema_fast_val < ema_slow_val:
        return "bearish"
    else:
        return "neutral"
