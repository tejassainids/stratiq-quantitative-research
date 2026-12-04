"""Base interface for market data providers."""

from abc import ABC, abstractmethod

import pandas as pd


class BaseDataProvider(ABC):
    """Abstract base class for market data providers."""

    @abstractmethod
    def get_historical_data(self, symbol: str) -> pd.DataFrame:
        """Fetch historical OHLCV data for a given stock symbol.

        Args:
            symbol: Stock ticker symbol (e.g. "RELIANCE", "AAPL").

        Returns:
            A pandas DataFrame with OHLCV data.
        """
