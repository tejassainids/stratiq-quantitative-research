"""Relative Strength Index (RSI) indicator."""

import numpy as np
import pandas as pd


def calculate_rsi(series: pd.Series, window: int = 14) -> pd.Series:
    """Calculate the Relative Strength Index (RSI) using Wilder's smoothing.

    The RSI is computed as follows:
    1. Price changes are calculated as the difference from the previous period.
    2. Gains and losses are separated (losses expressed as positive values).
    3. The initial average gain and average loss are the simple means of the
       first ``window`` price changes.
    4. Subsequent averages use Wilder's recursive smoothing:
          average = (previous_average * (window - 1) + current_value) / window
    5. RSI = 100 - (100 / (1 + RS)), where RS = average_gain / average_loss.

    Edge cases:
    - RSI = 100 when average loss is 0 but average gain > 0 (no downside).
    - RSI = 50 when both average gain and average loss are 0 (flat market).

    The first ``window`` output positions are NaN because the initial average
    requires ``window`` price changes (which start at position 1).

    Args:
        series: Input price series (e.g., Close prices).
        window: Lookback period for RSI. Defaults to 14. Must be a positive
            integer.

    Returns:
        A pandas Series containing the RSI values (0-100), aligned with the
        original index. The first ``window`` values are NaN.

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

    n = len(series)

    # Price changes from the previous period (first value is NaN).
    delta = series.diff()

    # Gains and losses expressed as positive values.
    gain = delta.where(delta > 0, 0.0)
    loss = (-delta).where(delta < 0, 0.0)

    # Initialize average gain and loss with NaN.
    avg_gain = pd.Series(np.nan, index=series.index, dtype=float)
    avg_loss = pd.Series(np.nan, index=series.index, dtype=float)

    # Initial simple average of the first `window` price changes
    # (positions 1 through window, since position 0 is NaN from diff).
    if n > window:
        avg_gain.iloc[window] = gain.iloc[1 : window + 1].mean()
        avg_loss.iloc[window] = loss.iloc[1 : window + 1].mean()

        # Wilder's recursive smoothing for subsequent observations.
        for i in range(window + 1, n):
            avg_gain.iloc[i] = (
                avg_gain.iloc[i - 1] * (window - 1) + gain.iloc[i]
            ) / window
            avg_loss.iloc[i] = (
                avg_loss.iloc[i - 1] * (window - 1) + loss.iloc[i]
            ) / window

    # Compute RSI = 100 - (100 / (1 + RS)), where RS = avg_gain / avg_loss.
    with np.errstate(divide="ignore", invalid="ignore"):
        rs = avg_gain / avg_loss
        rsi_values = 100.0 - (100.0 / (1.0 + rs))

    # Edge case: no downside (gains exist, zero losses) => RSI = 100.
    rsi_values = np.where(
        (avg_loss == 0) & (avg_gain > 0), 100.0, rsi_values
    )
    # Edge case: flat market (no gains and no losses) => RSI = 50.
    rsi_values = np.where(
        (avg_loss == 0) & (avg_gain == 0), 50.0, rsi_values
    )

    return pd.Series(rsi_values, index=series.index, name="RSI")
