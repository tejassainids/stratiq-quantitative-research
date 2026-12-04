"""Data cleaning utilities for the AI Quant Trading System."""

import pandas as pd

REQUIRED_COLUMNS = ("Open", "High", "Low", "Close", "Volume")
PRICE_COLUMNS = ("Open", "High", "Low", "Close")


def clean_ohlcv(data: pd.DataFrame) -> pd.DataFrame:
    """Clean OHLCV data and return a new DataFrame.

    The original input DataFrame is never modified. Cleaning rules:
    - Required columns must be present.
    - OHLCV columns are converted to numeric (invalid values become NaN).
    - Data is sorted chronologically by its date index.
    - Duplicate dates: the first occurrence is kept, later ones dropped.
    - Rows with missing price values are dropped (prices are never invented).
    - Rows with missing or invalid Volume values are dropped (zero volume preserved).
    - Rows with non-positive prices are dropped.
    - Rows violating OHLC relationships are dropped.
    - Zero-volume rows are preserved for investigation (not auto-deleted).

    Args:
        data: OHLCV DataFrame with a date index.

    Returns:
        A cleaned copy of the input with the original OHLCV columns.

    Raises:
        ValueError: If input is None or empty, or required columns are missing.
    """
    if data is None or len(data) == 0:
        raise ValueError("Input DataFrame is None or empty.")

    missing_columns = [col for col in REQUIRED_COLUMNS if col not in data.columns]
    if missing_columns:
        raise ValueError(f"Missing required columns: {missing_columns}")

    # Work on a copy of only the OHLCV columns so the original is never modified.
    df = data[list(REQUIRED_COLUMNS)].copy()

    # Convert to numeric; invalid values become NaN.
    df[list(REQUIRED_COLUMNS)] = df[list(REQUIRED_COLUMNS)].apply(
        pd.to_numeric, errors="coerce"
    )

    # Sort chronologically by date index.
    df = df.sort_index()

    # Duplicate dates: keep the first occurrence, drop later duplicates.
    # Rule: the earliest record for a given date is treated as authoritative.
    df = df[~df.index.duplicated(keep="first")]

    # Missing prices: drop rows where any price is missing (never invent prices).
    df = df.dropna(subset=list(PRICE_COLUMNS))

    # Missing or invalid volume: drop rows where Volume is missing or
    # non-numeric (coerced to NaN). Genuine zero-volume records are preserved.
    df = df.dropna(subset=["Volume"])

    # Non-positive prices: drop rows with any price <= 0.
    price_mask = (df[list(PRICE_COLUMNS)] > 0).all(axis=1)
    df = df[price_mask]

    # OHLC relationships: High must be >= Open, Low, Close;
    # Low must be <= Open, High, Close.
    # Rows violating these relationships are invalid and dropped.
    high = df["High"]
    low = df["Low"]
    open_ = df["Open"]
    close = df["Close"]

    valid_high = (high >= open_) & (high >= low) & (high >= close)
    valid_low = (low <= open_) & (low <= high) & (low <= close)
    df = df[valid_high & valid_low]

    # Zero-volume rows are preserved intentionally for downstream investigation.
    # They are not automatically deleted because zero volume may be legitimate
    # (e.g., suspended trading) and should be reviewed, not removed.

    return df
