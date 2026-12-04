"""Trend-following strategy using dual EMA and price filter."""

import pandas as pd

from src.indicators.ema import calculate_ema
from src.strategies.base import BaseStrategy


class TrendFollowingStrategy(BaseStrategy):
    """Trend-following strategy.

    Generates buy (+1) signals when the fast EMA is above the slow EMA and
    the close price is above the slow EMA (confirmed uptrend). Generates sell
    (-1) signals when the fast EMA is below the slow EMA and the close price
    is below the slow EMA (confirmed downtrend). Uses only data available up
    to each date (no look-ahead).
    """

    def __init__(
        self,
        fast_window: int = 12,
        slow_window: int = 26,
    ) -> None:
        """Initialize the strategy.

        Args:
            fast_window: Lookback period for the fast EMA.
            slow_window: Lookback period for the slow EMA.
        """
        if not isinstance(fast_window, int) or isinstance(fast_window, bool):
            raise TypeError("fast_window must be an integer.")
        if not isinstance(slow_window, int) or isinstance(slow_window, bool):
            raise TypeError("slow_window must be an integer.")
        if fast_window < 1:
            raise ValueError("fast_window must be a positive integer (>= 1).")
        if slow_window < 1:
            raise ValueError("slow_window must be a positive integer (>= 1).")
        if fast_window >= slow_window:
            raise ValueError("fast_window must be less than slow_window.")

        self.fast_window = fast_window
        self.slow_window = slow_window

    def generate_signals(self, data: pd.DataFrame) -> pd.Series:
        """Generate trend-following signals.

        Args:
            data: DataFrame with High, Low, Close columns and a date index.

        Returns:
            A pandas Series with +1 (buy), -1 (sell) or 0 (hold).
        """
        if not isinstance(data, pd.DataFrame):
            raise TypeError("data must be a pandas DataFrame.")
        if "Close" not in data.columns:
            raise ValueError("DataFrame must contain a 'Close' column.")
        if len(data) == 0:
            raise ValueError("DataFrame cannot be empty.")

        close = data["Close"]

        # Calculate EMAs using only past data (no look-ahead).
        fast_ema = calculate_ema(close, self.fast_window)
        slow_ema = calculate_ema(close, self.slow_window)

        signals = pd.Series(0, index=data.index, dtype=float)

        # Only generate signals when both EMAs are available.
        valid = fast_ema.notna() & slow_ema.notna()

        # Buy: fast EMA above slow EMA AND close above slow EMA (uptrend).
        buy_mask = (
            valid
            & (fast_ema > slow_ema)
            & (close > slow_ema)
        )
        # Sell: fast EMA below slow EMA AND close below slow EMA (downtrend).
        sell_mask = (
            valid
            & (fast_ema < slow_ema)
            & (close < slow_ema)
        )

        signals[buy_mask] = 1
        signals[sell_mask] = -1

        return signals
