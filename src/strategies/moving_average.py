"""Moving Average Crossover strategy."""

from typing import Literal

import pandas as pd

from src.indicators.ema import calculate_ema
from src.indicators.sma import calculate_sma
from src.strategies.base import BaseStrategy

MAType = Literal["sma", "ema"]


class MovingAverageCrossoverStrategy(BaseStrategy):
    """Moving Average Crossover strategy.

    Generates buy (+1) signals when the fast average crosses above the slow
    average, and sell (-1) signals when the fast average crosses below the
    slow average. Uses only data available up to each date (no look-ahead).
    """

    def __init__(
        self,
        fast_window: int = 10,
        slow_window: int = 30,
        ma_type: MAType = "sma",
    ) -> None:
        """Initialize the strategy.

        Args:
            fast_window: Lookback period for the fast moving average.
            slow_window: Lookback period for the slow moving average.
            ma_type: Either "sma" (Simple Moving Average) or "ema"
                (Exponential Moving Average).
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
        if ma_type not in ("sma", "ema"):
            raise ValueError('ma_type must be either "sma" or "ema".')

        self.fast_window = fast_window
        self.slow_window = slow_window
        self.ma_type = ma_type

    def generate_signals(self, data: pd.DataFrame) -> pd.Series:
        """Generate moving average crossover signals.

        Args:
            data: DataFrame with a Close column and a date index.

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

        # Calculate fast and slow averages (no look-ahead: only past data).
        if self.ma_type == "sma":
            fast_avg = calculate_sma(close, self.fast_window)
            slow_avg = calculate_sma(close, self.slow_window)
        else:
            fast_avg = calculate_ema(close, self.fast_window)
            slow_avg = calculate_ema(close, self.slow_window)

        signals = pd.Series(0, index=data.index, dtype=float)

        # Detect crossovers: compare current vs previous period.
        # Buy: fast crossed above slow.
        # Sell: fast crossed below slow.
        # Skip rows where either average is NaN (not enough history yet).
        valid = fast_avg.notna() & slow_avg.notna()
        fast_prev = fast_avg.shift(1)
        slow_prev = slow_avg.shift(1)

        buy_mask = (
            valid
            & (fast_prev <= slow_prev)
            & (fast_avg > slow_avg)
        )
        sell_mask = (
            valid
            & (fast_prev >= slow_prev)
            & (fast_avg < slow_avg)
        )

        signals[buy_mask] = 1
        signals[sell_mask] = -1

        return signals
