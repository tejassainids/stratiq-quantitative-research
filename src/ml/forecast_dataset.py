
"""Leakage-safe datasets for multi-horizon return forecasting."""

from typing import Any

import numpy as np
import pandas as pd

from src.ml.features import FeatureGenerator


class ForecastDatasetBuilder:
    """Build future-return datasets for configurable trading horizons."""

    TARGET_COLUMN = "target_return"
    OHLCV_COLUMNS = {"Open", "High", "Low", "Close", "Volume"}

    def __init__(self, horizons: tuple[int, ...] = (1, 3, 5, 10, 15, 20, 30, 60)):
        if not horizons or any(
            not isinstance(h, int) or isinstance(h, bool) or h <= 0
            for h in horizons
        ):
            raise ValueError("Horizons must contain positive integers.")

        self.horizons = tuple(sorted(set(horizons)))

    @staticmethod
    def _validate_data(data: pd.DataFrame) -> None:
        required = {"Open", "High", "Low", "Close", "Volume"}

        if not isinstance(data, pd.DataFrame):
            raise TypeError("data must be a pandas DataFrame.")

        missing = required.difference(data.columns)
        if missing:
            raise ValueError(f"Missing OHLCV columns: {sorted(missing)}")

        if data.empty:
            raise ValueError("Cannot build a forecast dataset from empty data.")

        if not data.index.is_monotonic_increasing:
            raise ValueError("Data index must be chronological.")

        if not data.index.is_unique:
            raise ValueError("Data index must contain unique timestamps.")

        if not np.isfinite(
            pd.to_numeric(data["Close"], errors="coerce").dropna()
        ).all():
            raise ValueError("Close prices must be finite.")

        if (data["Close"].dropna() <= 0).any():
            raise ValueError("Close prices must be positive.")

    def build_features(self, data: pd.DataFrame) -> pd.DataFrame:
        """Generate model features using historical/current data only."""
        self._validate_data(data)

        generated = FeatureGenerator(data).generate()

        if not isinstance(generated, pd.DataFrame):
            raise TypeError("FeatureGenerator must return a DataFrame.")

        if not generated.index.equals(data.index):
            raise ValueError("Feature index does not match market data index.")

        features = generated.drop(
            columns=[
                column
                for column in self.OHLCV_COLUMNS
                if column in generated.columns
            ],
            errors="ignore",
        ).copy()

        features = features.replace([np.inf, -np.inf], np.nan)

        if features.empty or len(features.columns) == 0:
            raise ValueError("No generated features are available.")

        if not all(pd.api.types.is_numeric_dtype(features[c]) for c in features):
            raise ValueError("All generated features must be numeric.")

        return features

    def build(
        self,
        data: pd.DataFrame,
        horizon: int,
    ) -> pd.DataFrame:
        """Build features and the future return target for one horizon.

        Target at time t:
            Close[t + horizon] / Close[t] - 1
        """
        if horizon not in self.horizons:
            raise ValueError(
                f"Unsupported horizon {horizon}. "
                f"Configured horizons: {self.horizons}"
            )

        features = self.build_features(data)
        close = pd.to_numeric(data["Close"], errors="coerce")

        future_return = close.shift(-horizon).div(close).sub(1.0)
        future_return.name = self.TARGET_COLUMN

        dataset = features.join(future_return)
        dataset = dataset.replace([np.inf, -np.inf], np.nan)
        dataset = dataset.dropna()

        if dataset.empty:
            raise ValueError(
                f"Insufficient valid observations for {horizon}-session forecast."
            )

        return dataset

    def chronological_split(
        self,
        dataset: pd.DataFrame,
        horizon: int,
        test_size: float = 0.20,
    ) -> dict[str, Any]:
        """Split chronologically, leaving an embargo of at least horizon rows."""
        if horizon not in self.horizons:
            raise ValueError("Horizon is not configured.")

        if not 0.0 < test_size < 0.5:
            raise ValueError("test_size must be between 0 and 0.5.")

        if self.TARGET_COLUMN not in dataset.columns:
            raise ValueError(f"Dataset must contain {self.TARGET_COLUMN}.")

        if not dataset.index.is_monotonic_increasing or not dataset.index.is_unique:
            raise ValueError("Dataset index must be sorted and unique.")

        split_at = int(len(dataset) * (1.0 - test_size))
        train_end = split_at - horizon

        if train_end < 20 or len(dataset) - split_at < 5:
            raise ValueError(
                "Insufficient observations after applying the forecast embargo. "
                "Use more historical data or a shorter horizon."
            )

        feature_columns = [
            column for column in dataset.columns
            if column != self.TARGET_COLUMN
        ]

        X = dataset[feature_columns]
        y = dataset[self.TARGET_COLUMN]

        return {
            "X_train": X.iloc[:train_end].copy(),
            "X_test": X.iloc[split_at:].copy(),
            "y_train": y.iloc[:train_end].copy(),
            "y_test": y.iloc[split_at:].copy(),
            "feature_columns": feature_columns,
            "train_start": str(X.index[0]),
            "train_end": str(X.index[train_end - 1]),
            "test_start": str(X.index[split_at]),
            "test_end": str(X.index[-1]),
            "embargo_rows": horizon,
        }
