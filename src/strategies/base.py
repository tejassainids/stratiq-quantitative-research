"""Base interface for trading strategies."""

from abc import ABC, abstractmethod

import pandas as pd


class BaseStrategy(ABC):
    """Abstract base class for all trading strategies.

    Concrete strategies must implement ``generate_signals`` and return a
    pandas Series of trading signals aligned with the input DataFrame's index.
    """

    @abstractmethod
    def generate_signals(self, data: pd.DataFrame) -> pd.Series:
        """Generate trading signals for the given market data.

        Args:
            data: OHLCV DataFrame with a date index and at least a Close
                column.

        Returns:
            A pandas Series with values +1 (buy), -1 (sell) or 0 (hold),
            aligned with the input index. NaN values indicate no signal
            can be generated (e.g., indicators not yet ready).
        """
