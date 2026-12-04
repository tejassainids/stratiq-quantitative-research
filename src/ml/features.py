"""Feature generation utilities for the ML module.

Generates ML-ready features from OHLCV data using existing indicator
implementations from ``src.indicators``. All features are calculated using
only past and current data -- no look-ahead bias is introduced.

Feature groups:
    * Price returns: 1-day and 5-day percentage returns.
    * Moving averages: SMA and EMA at multiple windows.
    * Momentum: RSI.
    * Trend: MACD line, signal, and histogram.
    * Volatility: ATR and rolling standard deviation of returns.
    * Volume: Volume change and volume ratio to its moving average.
    * Price position: Close relative to SMA/EMA.
"""

import numpy as np
import pandas as pd

from src.indicators.atr import calculate_atr
from src.indicators.ema import calculate_ema
from src.indicators.macd import calculate_macd
from src.indicators.rsi import calculate_rsi
from src.indicators.sma import calculate_sma


class FeatureGenerator:
    """Generates ML features from OHLCV data.

    All feature calculations use only historical data available up to each
    timestamp, ensuring no look-ahead bias. The output DataFrame preserves
    the original index and includes the original OHLCV columns for reference.
    Positive and negative infinity values in generated features are replaced
    with NaN.

    Args:
        data: OHLCV DataFrame with columns Open, High, Low, Close, Volume
            and a sorted datetime index.
    """

    def __init__(self, data: pd.DataFrame) -> None:
        """Initialize the feature generator.

        Args:
            data: OHLCV DataFrame with a date index.

        Raises:
            TypeError: If data is not a pandas DataFrame.
            ValueError: If required columns are missing or data is empty.
        """
        if not isinstance(data, pd.DataFrame):
            raise TypeError("data must be a pandas DataFrame.")
        if len(data) == 0:
            raise ValueError("data cannot be empty.")

        required_columns = ("Open", "High", "Low", "Close", "Volume")
        missing = [c for c in required_columns if c not in data.columns]
        if missing:
            raise ValueError(f"Missing required columns: {missing}")

        self.data = data.copy()
        self.close = self.data["Close"]
        self.volume = self.data["Volume"]
        self.high = self.data["High"]
        self.low = self.data["Low"]
        self.open_ = self.data["Open"]

    def _price_return(self, periods: int) -> pd.Series:
        """Calculate percentage price change over ``periods``.

        Args:
            periods: Number of periods to look back.

        Returns:
            Series of percentage returns aligned with the original index.
        """
        return self.close.pct_change(periods=periods)

    def _sma(self, window: int) -> pd.Series:
        """Calculate Simple Moving Average using existing indicator."""
        return calculate_sma(self.close, window)

    def _ema(self, window: int) -> pd.Series:
        """Calculate Exponential Moving Average using existing indicator."""
        return calculate_ema(self.close, window)

    def _rsi(self, window: int = 14) -> pd.Series:
        """Calculate RSI using existing indicator."""
        return calculate_rsi(self.close, window=window)

    def _macd(
        self, fast: int = 12, slow: int = 26, signal: int = 9
    ) -> pd.DataFrame:
        """Calculate MACD using existing indicator."""
        return calculate_macd(self.close, fast=fast, slow=slow, signal=signal)

    def _atr(self, window: int = 14) -> pd.Series:
        """Calculate ATR using existing indicator."""
        return calculate_atr(self.data, window=window)

    @staticmethod
    def _validate_window(window: int, name: str) -> int:
        """Validate that a window parameter is a positive integer.

        Args:
            window: Window value to validate.
            name: Parameter name for error messages.

        Returns:
            The validated window as an integer.

        Raises:
            TypeError: If window is not an integer or is a boolean.
            ValueError: If window is less than 1.
        """
        if not isinstance(window, int) or isinstance(window, bool):
            raise TypeError(f"{name} must be an integer.")
        if window < 1:
            raise ValueError(f"{name} must be a positive integer (>= 1).")
        return window

    def generate(
        self,
        sma_windows: tuple[int, ...] = (10, 20, 50),
        ema_windows: tuple[int, ...] = (10, 20),
        rsi_window: int = 14,
        macd_fast: int = 12,
        macd_slow: int = 26,
        macd_signal: int = 9,
        atr_window: int = 14,
        volatility_window: int = 20,
        volume_ma_window: int = 20,
    ) -> pd.DataFrame:
        """Generate all ML features.

        Args:
            sma_windows: Tuple of SMA window periods.
            ema_windows: Tuple of EMA window periods.
            rsi_window: RSI window period.
            macd_fast: MACD fast EMA period.
            macd_slow: MACD slow EMA period.
            macd_signal: MACD signal EMA period.
            atr_window: ATR window period.
            volatility_window: Rolling window for return volatility.
            volume_ma_window: Moving average window for volume.

        Returns:
            DataFrame with original OHLCV columns plus all generated
            features. NaN values are present for the initial periods where
            indicators require warm-up data. Positive and negative infinity
            values are replaced with NaN.
        """
        # Validate window parameters.
        self._validate_window(rsi_window, "rsi_window")
        self._validate_window(macd_fast, "macd_fast")
        self._validate_window(macd_slow, "macd_slow")
        self._validate_window(macd_signal, "macd_signal")
        self._validate_window(atr_window, "atr_window")
        self._validate_window(volatility_window, "volatility_window")
        self._validate_window(volume_ma_window, "volume_ma_window")
        for w in sma_windows:
            self._validate_window(w, "sma_windows")
        for w in ema_windows:
            self._validate_window(w, "ema_windows")

        df = self.data[["Open", "High", "Low", "Close", "Volume"]].copy()

        # --- Price returns ---
        df["return_1d"] = self._price_return(1)
        df["return_5d"] = self._price_return(5)

        # --- Simple Moving Averages ---
        for w in sma_windows:
            df[f"sma_{w}"] = self._sma(w)
            df[f"close_to_sma_{w}"] = self.close / df[f"sma_{w}"] - 1.0

        # --- Exponential Moving Averages ---
        for w in ema_windows:
            df[f"ema_{w}"] = self._ema(w)
            df[f"close_to_ema_{w}"] = self.close / df[f"ema_{w}"] - 1.0

        # --- RSI (column name reflects window) ---
        df[f"rsi_{rsi_window}"] = self._rsi(window=rsi_window)

        # --- MACD ---
        macd_df = self._macd(fast=macd_fast, slow=macd_slow, signal=macd_signal)
        df["macd"] = macd_df["MACD"]
        df["macd_signal"] = macd_df["Signal"]
        df["macd_histogram"] = macd_df["Histogram"]

        # --- ATR (column name reflects window) ---
        df[f"atr_{atr_window}"] = self._atr(window=atr_window)
        df[f"atr_ratio_{atr_window}"] = df[f"atr_{atr_window}"] / self.close

        # --- Volatility ---
        returns = self.close.pct_change()
        df[f"volatility_{volatility_window}"] = returns.rolling(
            window=volatility_window
        ).std()

        # --- Volume features ---
        df["volume_change_1d"] = self.volume.pct_change()
        volume_ma = self.volume.rolling(window=volume_ma_window).mean()
        df[f"volume_ratio_{volume_ma_window}"] = self.volume / volume_ma

        # Replace positive and negative infinity with NaN.
        df = df.replace([np.inf, -np.inf], np.nan)

        return df
