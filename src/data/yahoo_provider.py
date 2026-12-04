"""Yahoo Finance market data provider."""

import pandas as pd
import yfinance as yf

from src.data.base import BaseDataProvider


class YahooFinanceProvider(BaseDataProvider):
    """Market data provider that fetches data from Yahoo Finance."""

    def get_historical_data(self, symbol: str, period: str = "1y") -> pd.DataFrame:
        """Download historical OHLCV data for a symbol.

        Args:
            symbol: Stock ticker symbol (e.g. "RELIANCE", "AAPL").
            period: Data period to download (e.g. "1y", "6mo", "1d").

        Returns:
            A pandas DataFrame with OHLCV data.
        """
        ticker = yf.Ticker(symbol)
        return ticker.history(period=period)
