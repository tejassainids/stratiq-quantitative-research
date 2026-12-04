"""Average True Range (ATR) indicator."""

import numpy as np
import pandas as pd


def calculate_atr(data: pd.DataFrame, window: int = 14) -> pd.Series:
    """Calculate the Average True Range (ATR) using Wilder's smoothing.

    True Range (TR) is the greatest of:
    - High - Low
    - abs(High - Previous Close)
    - abs(Low - Previous Close)
    For the first row (no previous close), TR = High - Low.

    The initial ATR is the simple average of the first ``window`` True Range
    values. Subsequent values use Wilder's recursive smoothing:
        atr = (previous_atr * (window - 1) + current_tr) / window

    The first ``window - 1`` output positions are NaN.

    Args:
        data: DataFrame containing High, Low, and Close columns.
        window: Lookback period for ATR. Defaults to 14. Must be a positive
            integer.

    Returns:
        A pandas Series containing the ATR values, aligned with the original
        index. The first ``window - 1`` values are NaN.

    Raises:
        TypeError: If data is not a pandas DataFrame or window is not an int.
        ValueError: If data is empty, required columns are missing, or window
            is not a positive integer.
    """
    if not isinstance(data, pd.DataFrame):
        raise TypeError("data must be a pandas DataFrame.")

    if not isinstance(window, int) or isinstance(window, bool):
        raise TypeError("window must be an integer.")

    if window < 1:
        raise ValueError("window must be a positive integer (>= 1).")

    if len(data) == 0:
        raise ValueError("data cannot be empty.")

    required_columns = ("High", "Low", "Close")
    missing_columns = [col for col in required_columns if col not in data.columns]
    if missing_columns:
        raise ValueError(f"Missing required columns: {missing_columns}")

    n = len(data)

    # True Range components.
    high_low = data["High"] - data["Low"]
    high_prev_close = (data["High"] - data["Close"].shift(1)).abs()
    low_prev_close = (data["Low"] - data["Close"].shift(1)).abs()

    # True Range = max of the three components.
    true_range = pd.concat(
        [high_low, high_prev_close, low_prev_close], axis=1
    ).max(axis=1)

    # For the first row, previous close is unavailable, so TR = High - Low.
    if n > 0:
        true_range.iloc[0] = high_low.iloc[0]

    # Initialize ATR with NaN.
    atr = pd.Series(np.nan, index=data.index, dtype=float)

    # Initial simple average of the first `window` True Range values
    # (positions 0 through window - 1).
    if n >= window:
        atr.iloc[window - 1] = true_range.iloc[:window].mean()

        # Wilder's recursive smoothing for subsequent observations.
        for i in range(window, n):
            atr.iloc[i] = (
                atr.iloc[i - 1] * (window - 1) + true_range.iloc[i]
            ) / window

    return atr
