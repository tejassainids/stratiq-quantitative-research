"""Preprocessing utilities for the ML module.

Handles missing value imputation and feature scaling. The pipeline is fit
exclusively on training data to prevent data leakage, then applied to test
data and future predictions using the same fitted parameters.
"""

import joblib
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler


class PreprocessingPipeline:
    """Preprocessing pipeline for ML features.

    Combines missing value imputation and feature scaling. The pipeline is
    fit on training data only, then used to transform both training and
    test data, as well as future prediction data. This ensures no data
    leakage from test or future observations into the training process.

    Attributes:
        imputer: Fitted SimpleImputer instance (median strategy).
        scaler: Fitted StandardScaler instance.
        feature_names: List of feature column names in the order they were
            fit.
        is_fitted: Boolean indicating whether the pipeline has been fit.
    """

    def __init__(
        self,
        impute_strategy: str = "median",
        scale: bool = True,
    ) -> None:
        """Initialize the preprocessing pipeline.

        Args:
            impute_strategy: Strategy for imputing missing values.
                Passed to ``sklearn.impute.SimpleImputer``. Common values:
                "mean", "median", "most_frequent", "constant".
            scale: Whether to apply StandardScaler after imputation.
        """
        if impute_strategy not in ("mean", "median", "most_frequent", "constant"):
            raise ValueError(
                "impute_strategy must be one of: 'mean', 'median', "
                "'most_frequent', 'constant'."
            )

        self.impute_strategy = impute_strategy
        self.scale = scale

        self.imputer: SimpleImputer | None = None
        self.scaler: StandardScaler | None = None
        self.feature_names: list[str] | None = None
        self.is_fitted: bool = False

    def fit(self, X: pd.DataFrame) -> "PreprocessingPipeline":
        """Fit the pipeline on training data.

        Computes imputation statistics (median/mean) and scaling parameters
        (mean/std) from the training data only. These parameters are then
        used to transform any subsequent data.

        Args:
            X: Training feature matrix. Must contain only numeric columns.

        Returns:
            Self (for method chaining).

        Raises:
            TypeError: If X is not a pandas DataFrame.
            ValueError: If X is empty, contains non-numeric columns, or
                contains non-finite values.
        """
        if not isinstance(X, pd.DataFrame):
            raise TypeError("X must be a pandas DataFrame.")
        if len(X) == 0:
            raise ValueError("X cannot be empty.")

        non_numeric = X.select_dtypes(exclude=[np.number]).columns
        if len(non_numeric) > 0:
            raise ValueError(
                f"X contains non-numeric columns: {list(non_numeric)}. "
                "Ensure all features are numeric before fitting."
            )

        # Reject positive and negative infinity in training data (NaN is
        # allowed for imputation).
        inf_mask = np.isinf(X.values)
        if inf_mask.any():
            bad_cols = X.columns[inf_mask.any(axis=0)].tolist()
            raise ValueError(
                f"X contains infinite values (inf or -inf) in columns: "
                f"{bad_cols}. Remove or impute infinite values before fitting."
            )

        # Detect entirely NaN columns during fit and raise a clear error.
        entirely_nan_cols = X.columns[X.isna().all()].tolist()
        if entirely_nan_cols:
            raise ValueError(
                f"X contains entirely missing (all-NaN) columns: "
                f"{entirely_nan_cols}. These columns cannot be imputed "
                f"because there is no observed data to learn from."
            )

        self.feature_names = list(X.columns)

        # Fit imputer on training data.
        self.imputer = SimpleImputer(strategy=self.impute_strategy)
        X_imputed = self.imputer.fit_transform(X)

        # After imputation, verify no non-finite values remain.
        if not np.isfinite(X_imputed).all():
            raise ValueError(
                "Imputation produced non-finite values. Check input data "
                "for columns that are entirely missing or invalid."
            )

        # Fit scaler on imputed training data.
        if self.scale:
            self.scaler = StandardScaler()
            self.scaler.fit(X_imputed)

        self.is_fitted = True
        return self

    def transform(self, X: pd.DataFrame) -> pd.DataFrame:
        """Transform data using fitted parameters.

        Applies imputation and scaling using parameters learned during
        ``fit()``. No new statistics are computed from the input data,
        ensuring no data leakage.

        Args:
            X: Feature matrix to transform. Must have the same columns
                in the same order as the training data.

        Returns:
            Transformed DataFrame with the same index and column names
            as the input.

        Raises:
            ValueError: If the pipeline has not been fit, or if X has
                different columns than the training data, or if X contains
                non-finite values.
        """
        if not self.is_fitted:
            raise ValueError(
                "PreprocessingPipeline has not been fit. Call fit() "
                "before transform()."
            )

        if not isinstance(X, pd.DataFrame):
            raise TypeError("X must be a pandas DataFrame.")

        if self.feature_names is not None:
            missing = [c for c in self.feature_names if c not in X.columns]
            extra = [c for c in X.columns if c not in self.feature_names]
            if missing:
                raise ValueError(
                    f"X is missing columns from training data: {missing}"
                )
            if extra:
                raise ValueError(
                    f"X contains unexpected columns: {extra}. "
                    f"Expected columns: {self.feature_names}"
                )
            # Reorder columns to match training order.
            X = X[self.feature_names]

        # Reject positive and negative infinity in transform data (NaN is
        # allowed for imputation).
        inf_mask = np.isinf(X.values)
        if inf_mask.any():
            bad_cols = X.columns[inf_mask.any(axis=0)].tolist()
            raise ValueError(
                f"X contains infinite values (inf or -inf) in columns: "
                f"{bad_cols}. Remove or impute infinite values before "
                f"transforming."
            )

        # Impute missing values using training statistics.
        X_imputed = self.imputer.transform(X)

        # Verify imputed data contains only finite values.
        if not np.isfinite(X_imputed).all():
            raise ValueError(
                "Transform produced non-finite values after imputation. "
                "This may indicate a column that was entirely missing in "
                "training data."
            )

        # Scale using training statistics.
        if self.scale and self.scaler is not None:
            X_scaled = self.scaler.transform(X_imputed)
        else:
            X_scaled = X_imputed

        return pd.DataFrame(X_scaled, index=X.index, columns=X.columns)

    def fit_transform(self, X: pd.DataFrame) -> pd.DataFrame:
        """Fit the pipeline on X and immediately transform X.

        Convenience method equivalent to ``fit(X).transform(X)``.

        Args:
            X: Training feature matrix.

        Returns:
            Transformed DataFrame.
        """
        self.fit(X)
        return self.transform(X)

    def save(self, filepath: str) -> None:
        """Save the fitted pipeline to disk using joblib.

        Args:
            filepath: Path to save the pipeline (e.g.,
                "models/preprocessor.joblib").

        Raises:
            ValueError: If the pipeline has not been fit.
        """
        if not self.is_fitted:
            raise ValueError(
                "Cannot save an unfitted pipeline. Call fit() first."
            )

        joblib.dump(self, filepath)

    @staticmethod
    def load(filepath: str) -> "PreprocessingPipeline":
        """Load a fitted pipeline from disk.

        Args:
            filepath: Path to the saved pipeline file.

        Returns:
            Loaded PreprocessingPipeline instance.
        """
        return joblib.load(filepath)
