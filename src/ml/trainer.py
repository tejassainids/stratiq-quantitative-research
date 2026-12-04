"""Model training utilities for the ML module.

Trains scikit-learn classification models (Logistic Regression and Random
Forest) on preprocessed feature data and saves them to disk using joblib.
Models are saved in the project-level ``models/`` directory, not inside
``src/``.
"""

import os
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression

MODELS_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "models",
)


class ModelTrainer:
    """Trains and saves ML classification models.

    Supports two baseline models:
    * Logistic Regression -- linear, interpretable baseline.
    * Random Forest -- non-linear ensemble method.

    Models are saved using joblib to the project-level ``models/``
    directory.

    Attributes:
        model: The trained scikit-learn estimator (None until trained).
        model_name: Name of the model type used.
    """

    SUPPORTED_MODELS = ("logistic_regression", "random_forest")

    def __init__(
        self,
        model_type: str = "logistic_regression",
        model_params: dict[str, Any] | None = None,
    ) -> None:
        """Initialize the model trainer.

        Args:
            model_type: Type of model to train. Either "logistic_regression"
                or "random_forest".
            model_params: Optional dictionary of parameters passed to the
                scikit-learn estimator constructor.

        Raises:
            ValueError: If model_type is not supported.
        """
        if model_type not in self.SUPPORTED_MODELS:
            raise ValueError(
                f"model_type must be one of {self.SUPPORTED_MODELS}. "
                f"Got: {model_type}"
            )

        self.model_type = model_type
        self.model_params = model_params or {}
        self.model: Any = None

    def _create_estimator(self) -> Any:
        """Create a scikit-learn estimator instance based on model_type.

        Returns:
            An unfitted scikit-learn classifier.
        """
        if self.model_type == "logistic_regression":
            default_params = {
                "max_iter": 1000,
                "random_state": 42,
            }
            default_params.update(self.model_params)
            return LogisticRegression(**default_params)

        if self.model_type == "random_forest":
            default_params = {
                "n_estimators": 100,
                "max_depth": 5,
                "random_state": 42,
            }
            default_params.update(self.model_params)
            return RandomForestClassifier(**default_params)

        raise ValueError(f"Unsupported model type: {self.model_type}")

    def train(
        self,
        X_train: pd.DataFrame,
        y_train: pd.Series,
    ) -> Any:
        """Train the model on the provided data.

        Args:
            X_train: Training feature matrix.
            y_train: Training target Series (0 = down, 1 = up).

        Returns:
            The trained scikit-learn estimator.

        Raises:
            TypeError: If X_train is not a DataFrame or y_train is not a
                Series.
            ValueError: If X_train or y_train is empty, if they have
                mismatched indexes, if X_train contains NaN or infinite
                values, if y_train does not contain exactly the classes
                0 and 1, or if both classes are not present.
        """
        if not isinstance(X_train, pd.DataFrame):
            raise TypeError("X_train must be a pandas DataFrame.")
        if not isinstance(y_train, pd.Series):
            raise TypeError("y_train must be a pandas Series.")
        if len(X_train) == 0:
            raise ValueError("X_train cannot be empty.")
        if len(y_train) == 0:
            raise ValueError("y_train cannot be empty.")

        # Verify identical indexes.
        if not X_train.index.equals(y_train.index):
            raise ValueError(
                "X_train and y_train must have identical indexes."
            )

        # Reject NaN and infinite feature values.
        if X_train.isna().any().any():
            bad_cols = X_train.columns[X_train.isna().any()].tolist()
            raise ValueError(
                f"X_train contains NaN values in columns: {bad_cols}. "
                "Preprocess features before training."
            )
        if not np.isfinite(X_train.values).all():
            bad_cols = X_train.columns[~np.isfinite(X_train.values).all(axis=0)].tolist()
            raise ValueError(
                f"X_train contains non-finite values in columns: {bad_cols}. "
                "Preprocess features before training."
            )

        # Validate binary target labels (0 and 1).
        unique_labels = set(y_train.dropna().unique())
        valid_labels = {0, 1}
        if not unique_labels.issubset(valid_labels):
            raise ValueError(
                f"y_train contains labels outside {{0, 1}}: "
                f"{unique_labels - valid_labels}."
            )
        if unique_labels != valid_labels:
            raise ValueError(
                "y_train must contain both classes (0 and 1). "
                f"Found only: {sorted(unique_labels)}."
            )

        self.model = self._create_estimator()
        self.model.fit(X_train, y_train)
        return self.model

    def save(self, filepath: str | None = None) -> str:
        """Save the trained model to disk using joblib.

        Args:
            filepath: Path to save the model. If None, saves to the
                project-level ``models/`` directory with a filename based
                on the model type.

        Returns:
            The path where the model was saved.

        Raises:
            ValueError: If no model has been trained yet.
        """
        if self.model is None:
            raise ValueError(
                "No model has been trained. Call train() before save()."
            )

        if filepath is None:
            os.makedirs(MODELS_DIR, exist_ok=True)
            filepath = os.path.join(MODELS_DIR, f"{self.model_type}.joblib")

        # Ensure the directory exists.
        os.makedirs(os.path.dirname(os.path.abspath(filepath)), exist_ok=True)

        joblib.dump(self.model, filepath)
        return filepath

    @staticmethod
    def load(filepath: str) -> Any:
        """Load a trained model from disk.

        Args:
            filepath: Path to the saved model file.

        Returns:
            The loaded scikit-learn estimator.
        """
        return joblib.load(filepath)
