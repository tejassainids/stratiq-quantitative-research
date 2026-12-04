"""Dataset construction utilities for the ML module.

Builds the feature matrix (X) and target labels (y) from OHLCV data with
generated features. Ensures chronological alignment and prevents data
leakage by using only past information for feature calculation and shifting
the target by one period.
"""

from typing import Any

import numpy as np
import pandas as pd


class DatasetBuilder:
    """Constructs feature matrices and target labels for ML training.

    The target label represents the next trading session's direction:
    * 1 (up): Close[t+1] > Close[t]
    * 0 (down): Close[t+1] <= Close[t]

    Features at time t use only data available up to and including time t.
    The target at time t depends on Close[t+1], which is unknown at time t
    during live trading -- this is the correct supervised learning setup
    for direction prediction.

    Args:
        feature_df: DataFrame containing OHLCV columns and feature columns,
            with a sorted datetime index and no duplicate entries.
    """

    def __init__(self, feature_df: pd.DataFrame) -> None:
        """Initialize the dataset builder.

        Args:
            feature_df: DataFrame with OHLCV columns and feature columns.

        Raises:
            TypeError: If feature_df is not a pandas DataFrame.
            ValueError: If feature_df is empty, missing Close column,
                has duplicate index entries, or index is not chronologically
                sorted.
        """
        if not isinstance(feature_df, pd.DataFrame):
            raise TypeError("feature_df must be a pandas DataFrame.")
        if len(feature_df) == 0:
            raise ValueError("feature_df cannot be empty.")
        if "Close" not in feature_df.columns:
            raise ValueError("feature_df must contain a 'Close' column.")

        if not feature_df.index.is_unique:
            raise ValueError("feature_df index contains duplicate entries.")
        if not feature_df.index.is_monotonic_increasing:
            raise ValueError(
                "feature_df index must be sorted in chronological order."
            )

        self.feature_df = feature_df.copy()
        self.close = self.feature_df["Close"]

    def create_target(self) -> pd.Series:
        """Create the next-session direction target label.

        Target = 1 if Close[t+1] > Close[t], else 0.
        A target is missing (NA) whenever either the current Close or the
        next-session Close is missing. The final observation always has a
        missing target because there is no future close to compare against.

        Returns:
            Series of target labels (0 or 1), aligned with the input index.
            Missing values are represented as pd.NA.
        """
        next_close = self.close.shift(-1)
        # A target is computable only when both current and next close exist.
        valid = self.close.notna() & next_close.notna()
        target = pd.Series(pd.NA, index=self.close.index, dtype="Int64")
        target[valid] = (next_close[valid] > self.close[valid]).astype("Int64")
        return target

    def build(
        self,
        feature_columns: list[str],
        target_column: str = "target",
    ) -> tuple[pd.DataFrame, pd.Series]:
        """Build feature matrix X and target Series y.

        Rows with NaN in any feature column or in the target are dropped.
        This removes the warm-up periods required by rolling indicators
        and the final observation (which has no next-day target).

        Args:
            feature_columns: List of column names to use as features.
            target_column: Name for the target column in the internal
                DataFrame. Defaults to "target".

        Returns:
            Tuple of (X, y) where X is a DataFrame of features and y is a
            Series of binary target labels (0 = down, 1 = up).

        Raises:
            ValueError: If any feature column is missing from the DataFrame.
        """
        missing = [c for c in feature_columns if c not in self.feature_df.columns]
        if missing:
            raise ValueError(f"Missing feature columns: {missing}")

        df = self.feature_df.copy()
        df[target_column] = self.create_target()

        # Select feature columns and target.
        X = df[feature_columns].copy()
        y = df[target_column].copy()

        # Drop rows where any feature is NaN (indicator warm-up) or target
        # is NaN (last observation has no future data).
        valid = X.notna().all(axis=1) & y.notna()
        X = X[valid]
        y = y[valid]

        if len(X) == 0:
            raise ValueError(
                "No valid samples remain after dropping NaN values. "
                "Check that the feature DataFrame contains sufficient "
                "history for all indicators."
            )

        return X, y

    @staticmethod
    def chronological_split(
        X: pd.DataFrame,
        y: pd.Series,
        train_ratio: float = 0.8,
    ) -> tuple[pd.DataFrame, pd.DataFrame, pd.Series, pd.Series]:
        """Split data chronologically into training and test sets.

        The first ``train_ratio`` fraction of observations (by time order)
        is used for training; the remainder is used for testing. No
        shuffling is performed, preserving temporal order and preventing
        look-ahead bias.

        Args:
            X: Feature matrix.
            y: Target Series.
            train_ratio: Fraction of data to use for training (0 to 1
                exclusive).

        Returns:
            Tuple of (X_train, X_test, y_train, y_test).

        Raises:
            TypeError: If X is not a DataFrame or y is not a Series.
            ValueError: If train_ratio is not between 0 and 1 exclusive,
                if X and y have different indexes, if the index is not
                chronologically sorted, or if the split would result in
                empty train or test sets.
        """
        if not isinstance(X, pd.DataFrame):
            raise TypeError("X must be a pandas DataFrame.")
        if not isinstance(y, pd.Series):
            raise TypeError("y must be a pandas Series.")
        if len(X) == 0:
            raise ValueError("X cannot be empty.")
        if len(y) == 0:
            raise ValueError("y cannot be empty.")

        if not X.index.equals(y.index):
            raise ValueError("X and y must have identical indexes.")

        if not X.index.is_monotonic_increasing:
            raise ValueError(
                "X index must be sorted in chronological order."
            )

        if not isinstance(train_ratio, (int, float)) or isinstance(
            train_ratio, bool
        ):
            raise TypeError("train_ratio must be a numeric value.")
        if train_ratio <= 0 or train_ratio >= 1:
            raise ValueError("train_ratio must be between 0 and 1 exclusive.")

        n = len(X)
        split_idx = int(n * train_ratio)

        if split_idx < 1 or n - split_idx < 1:
            raise ValueError(
                "train_ratio results in empty train or test set. "
                "Adjust train_ratio or provide more data."
            )

        X_train = X.iloc[:split_idx]
        X_test = X.iloc[split_idx:]
        y_train = y.iloc[:split_idx]
        y_test = y.iloc[split_idx:]

        return X_train, X_test, y_train, y_test

    @staticmethod
    def get_feature_info(X: pd.DataFrame) -> dict[str, Any]:
        """Return summary information about the feature matrix.

        Args:
            X: Feature matrix DataFrame.

        Returns:
            Dictionary with feature count, column names, and NaN counts.
        """
        return {
            "n_features": X.shape[1],
            "feature_names": list(X.columns),
            "n_samples": X.shape[0],
            "nan_counts": X.isna().sum().to_dict(),
        }
