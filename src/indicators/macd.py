"""Moving Average Convergence Divergence (MACD) indicator."""

import pandas as pd


def calculate_macd(
    series: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9
) -> pd.DataFrame:
    """Calculate the Moving Average Convergence Divergence (MACD).

    The MACD line is the difference between a fast EMA and a slow EMA. The
    signal line is an EMA of the MACD line. The histogram is the difference
    between the MACD line and the signal line.

    Each EMA uses a warm-up period (min_periods equal to its span), so the
    first ``span - 1`` values of each EMA are NaN. Consequently, the MACD line
    is NaN until both EMAs are available (after ``slow - 1`` periods), and the
    Signal line is NaN until ``slow + signal - 2`` periods.

    Args:
        series: Input price series (e.g., Close prices).
        fast: Fast EMA period. Must be a positive integer less than slow.
        slow: Slow EMA period. Must be a positive integer greater than fast.
        signal: Signal EMA period applied to the MACD line. Must be a positive
            integer.

    Returns:
        A pandas DataFrame with columns MACD, Signal, and Histogram, aligned
        with the original index.

    Raises:
        TypeError: If series is not a pandas Series or any period is not an int.
        ValueError: If series is empty, any period is not positive, or
            fast >= slow.
    """
    if not isinstance(series, pd.Series):
        raise TypeError("series must be a pandas Series.")

    for name, value in (("fast", fast), ("slow", slow), ("signal", signal)):
        if not isinstance(value, int) or isinstance(value, bool):
            raise TypeError(f"{name} must be an integer.")
        if value < 1:
            raise ValueError(f"{name} must be a positive integer (>= 1).")

    if fast >= slow:
        raise ValueError("fast must be less than slow.")

    if len(series) == 0:
        raise ValueError("series cannot be empty.")

    # Fast and slow EMAs with warm-up periods.
    ema_fast = series.ewm(span=fast, adjust=False, min_periods=fast).mean()
    ema_slow = series.ewm(span=slow, adjust=False, min_periods=slow).mean()

    # MACD line = fast EMA - slow EMA.
    macd_line = ema_fast - ema_slow

    # Signal line = EMA of the MACD line with warm-up period.
    signal_line = macd_line.ewm(
        span=signal, adjust=False, min_periods=signal
    ).mean()

    # Histogram = MACD line - Signal line.
    histogram = macd_line - signal_line

    return pd.DataFrame(
        {
            "MACD": macd_line,
            "Signal": signal_line,
            "Histogram": histogram,
        },
        index=series.index,
    )
