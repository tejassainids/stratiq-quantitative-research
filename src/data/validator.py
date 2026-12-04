
import pandas as pd

# Required columns for market data
REQUIRED_COLUMNS = ["Open", "High", "Low", "Close", "Volume"]
PRICE_COLUMNS = ["Open", "High", "Low", "Close"]


def validate_ohlcv(data: pd.DataFrame) -> dict:
    """Check the quality of an OHLCV dataset."""

    # Store all validation results
    report = {
        "is_valid": True,
        "errors": [],
        "warnings": [],
        "missing_values": {},
        "duplicate_dates": 0,
        "invalid_high": 0,
        "invalid_low": 0,
        "zero_volume": 0,
        "negative_volume": 0,
    }

    # Check whether the dataset is empty
    if data is None or data.empty:
        report["is_valid"] = False
        report["errors"].append("Dataset is empty.")
        return report

    # Check required columns
    missing_columns = [col for col in REQUIRED_COLUMNS if col not in data.columns]

    if missing_columns:
        report["is_valid"] = False
        report["errors"].append(f"Missing columns: {missing_columns}")
        return report

    # Check missing values
    missing = data[REQUIRED_COLUMNS].isnull().sum()
    report["missing_values"] = missing.to_dict()

    if missing.sum() > 0:
        report["is_valid"] = False
        report["errors"].append("Missing values found.")

    # Check duplicate dates
    report["duplicate_dates"] = int(data.index.duplicated().sum())

    if report["duplicate_dates"] > 0:
        report["is_valid"] = False
        report["errors"].append("Duplicate dates found.")

    # Convert market columns to numeric values for validation
    numeric = data[REQUIRED_COLUMNS].apply(
        pd.to_numeric, errors="coerce"
    )

    # Detect non-numeric values
    invalid_numeric = numeric.isna() & data[REQUIRED_COLUMNS].notna()

    if invalid_numeric.any().any():
        report["is_valid"] = False
        report["errors"].append("Non-numeric values found.")

    # Check OHLC relationships
    prices = numeric[PRICE_COLUMNS]

    invalid_high = (
        (prices["High"] < prices["Open"]) |
        (prices["High"] < prices["Low"]) |
        (prices["High"] < prices["Close"])
    )

    invalid_low = (
        (prices["Low"] > prices["Open"]) |
        (prices["Low"] > prices["High"]) |
        (prices["Low"] > prices["Close"])
    )

    report["invalid_high"] = int(invalid_high.sum())
    report["invalid_low"] = int(invalid_low.sum())

    if report["invalid_high"] > 0 or report["invalid_low"] > 0:
        report["is_valid"] = False
        report["errors"].append("Invalid OHLC relationships found.")

    # Check zero and negative volume separately
    report["zero_volume"] = int((numeric["Volume"] == 0).sum())
    report["negative_volume"] = int((numeric["Volume"] < 0).sum())

    if report["zero_volume"] > 0:
        report["warnings"].append("Zero-volume records found.")

    if report["negative_volume"] > 0:
        report["is_valid"] = False
        report["errors"].append("Negative volume found.")

    # Check for zero or negative prices
    invalid_prices = (prices <= 0).any(axis=1)

    if invalid_prices.any():
        report["is_valid"] = False
        report["errors"].append("Zero or negative prices found.")

    return report
