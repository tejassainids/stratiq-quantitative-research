"""Exponential Moving Average (EMA) indicator."""

import pandas as pd


def calculate_ema(series: pd.Series, window: int) -> pd.Series:
    """Calculate the Exponential Moving Average of a pandas Series.

    Uses exponential weighting via pandas ewm with adjust=False, consistent
    with most trading platforms. The result preserves the original index.

    Args:
        series: Input price series (e.g., Close prices).
        window: Number of periods for the EMA. Must be a positive integer.

    Returns:
        A pandas Series containing the EMA values, aligned with the original
        index. The first window - 1 values are NaN.

    Raises:
        TypeError: If series is not a pandas Series or window is not an int.
        ValueError: If series is empty or window is not a positive integer.
    """
    if not isinstance(series, pd.Series):
        raise TypeError("series must be a pandas Series.")

    if not isinstance(window, int) or isinstance(window, bool):
        raise TypeError("window must be an integer.")

    if window < 1:
        raise ValueError("window must be a positive integer (>= 1).")

    if len(series) == 0:
        raise ValueError("series cannot be empty.")

    # adjust=False gives the recursive EMA formulation. min_periods=window
    # ensures the first window - 1 values are NaN until a full window is
    # available.
    return series.ewm(span=window, adjust=False, min_periods=window).mean()
