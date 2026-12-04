"""RSI-based mean reversion strategy."""

import math

import pandas as pd

from src.indicators.rsi import calculate_rsi
from src.strategies.base import BaseStrategy


class RSIStrategy(BaseStrategy):
    """RSI mean reversion strategy.

    Generates buy (+1) signals when RSI crosses upward through the oversold
    threshold (price may be undervalued). Generates sell (-1) signals when
    RSI crosses downward through the overbought threshold (price may be
    overvalued). Uses only data available up to each date (no look-ahead).
    """

    def __init__(
        self,
        rsi_window: int = 14,
        oversold: float = 30.0,
        overbought: float = 70.0,
    ) -> None:
        """Initialize the strategy.

        Args:
            rsi_window: Lookback period for RSI calculation.
            oversold: RSI level below which the market is considered
                oversold (buy zone). Must be between 0 and 100.
            overbought: RSI level above which the market is considered
                overbought (sell zone). Must be between 0 and 100.
        """
        if not isinstance(rsi_window, int) or isinstance(rsi_window, bool):
            raise TypeError("rsi_window must be an integer.")
        if rsi_window < 1:
            raise ValueError("rsi_window must be a positive integer (>= 1).")
        if not isinstance(oversold, (int, float)) or isinstance(oversold, bool):
            raise TypeError("oversold must be a numeric value.")
        if not isinstance(overbought, (int, float)) or isinstance(overbought, bool):
            raise TypeError("overbought must be a numeric value.")
        if not math.isfinite(oversold):
            raise ValueError("oversold must be a finite numeric value.")
        if not math.isfinite(overbought):
            raise ValueError("overbought must be a finite numeric value.")
        if oversold < 0 or oversold > 100:
            raise ValueError("oversold must be between 0 and 100.")
        if overbought < 0 or overbought > 100:
            raise ValueError("overbought must be between 0 and 100.")
        if oversold >= overbought:
            raise ValueError("oversold must be less than overbought.")

        self.rsi_window = rsi_window
        self.oversold = float(oversold)
        self.overbought = float(overbought)

    def generate_signals(self, data: pd.DataFrame) -> pd.Series:
        """Generate RSI mean reversion signals.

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

        # Calculate RSI using only past data (no look-ahead).
        rsi = calculate_rsi(close, self.rsi_window)

        signals = pd.Series(0, index=data.index, dtype=float)

        # Detect threshold crossovers: compare current vs previous RSI.
        # Buy: RSI crossed upward through oversold (prev <= oversold, curr > oversold).
        # Sell: RSI crossed downward through overbought (prev >= overbought, curr < overbought).
        # Skip rows where RSI is NaN (not enough history yet).
        valid = rsi.notna()
        rsi_prev = rsi.shift(1)

        buy_mask = (
            valid
            & (rsi_prev <= self.oversold)
            & (rsi > self.oversold)
        )
        sell_mask = (
            valid
            & (rsi_prev >= self.overbought)
            & (rsi < self.overbought)
        )

        signals[buy_mask] = 1
        signals[sell_mask] = -1

        return signals
