"""Simple Moving Average (SMA) indicator."""

import pandas as pd


def calculate_sma(series: pd.Series, window: int) -> pd.Series:
    """Calculate the Simple Moving Average of a pandas Series.

    SMA is computed as the rolling mean over the specified window. The result
    preserves the original index, with NaN values for the first window - 1
    observations where a full window is not yet available.

    Args:
        series: Input price series (e.g., Close prices).
        window: Number of periods to average over. Must be a positive integer.

    Returns:
        A pandas Series containing the SMA values, aligned with the original
        index.

    Raises:
        ValueError: If series is empty or window is not a positive integer.
        TypeError: If series is not a pandas Series or window is not an int.
    """
    if not isinstance(series, pd.Series):
        raise TypeError("series must be a pandas Series.")

    if not isinstance(window, int) or isinstance(window, bool):
        raise TypeError("window must be an integer.")

    if window < 1:
        raise ValueError("window must be a positive integer (>= 1).")

    if len(series) == 0:
        raise ValueError("series cannot be empty.")

    # Rolling mean over the window; min_periods=window ensures NaN until
    # a full window of data is available.
    return series.rolling(window=window, min_periods=window).mean()
