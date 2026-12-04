"""Model prediction utilities for the ML module.

Loads trained scikit-learn models from disk and generates predictions on
new feature data. Applies the fitted preprocessing pipeline (imputation
and scaling) before prediction to ensure consistency with training.
"""

from typing import Any

import joblib
import numpy as np
import pandas as pd

from src.ml.preprocessing import PreprocessingPipeline


class ModelPredictor:
    """Loads trained models and generates predictions.

    Wraps a trained scikit-learn classifier and a fitted
    PreprocessingPipeline to provide a simple interface for generating
    direction predictions (up/down) on new feature data.

    Attributes:
        model: The loaded scikit-learn estimator.
        preprocessor: The fitted PreprocessingPipeline instance.
        feature_names: List of feature names expected by the model.
    """

    def __init__(
        self,
        model: Any,
        preprocessor: PreprocessingPipeline,
    ) -> None:
        """Initialize the predictor.

        Args:
            model: A trained scikit-learn classifier (e.g., LogisticRegression
                or RandomForestClassifier).
            preprocessor: A fitted PreprocessingPipeline instance.
        """
        if not hasattr(model, "predict"):
            raise TypeError("model must have a predict method.")
        if not isinstance(preprocessor, PreprocessingPipeline):
            raise TypeError(
                "preprocessor must be a PreprocessingPipeline instance."
            )
        if not preprocessor.is_fitted:
            raise ValueError("preprocessor must be fitted before use.")

        self.model = model
        self.preprocessor = preprocessor
        self.feature_names = preprocessor.feature_names

    def predict(self, X: pd.DataFrame) -> pd.Series:
        """Generate direction predictions (0 = down, 1 = up).

        Args:
            X: Feature matrix with the same columns as the training data.

        Returns:
            Series of predicted labels (0 or 1), aligned with the input
            index.

        Raises:
            TypeError: If X is not a pandas DataFrame.
            ValueError: If X has different columns than the training data.
        """
        if not isinstance(X, pd.DataFrame):
            raise TypeError("X must be a pandas DataFrame.")

        X_processed = self.preprocessor.transform(X)
        predictions = self.model.predict(X_processed)
        return pd.Series(predictions, index=X.index, name="prediction")

    def predict_proba(self, X: pd.DataFrame) -> pd.DataFrame:
        """Generate prediction probabilities.

        Args:
            X: Feature matrix with the same columns as the training data.

        Returns:
            DataFrame with columns for each class probability
            (typically "prob_0" and "prob_1"), aligned with the input
            index.

        Raises:
            TypeError: If X is not a pandas DataFrame.
            ValueError: If the model does not support predict_proba.
        """
        if not isinstance(X, pd.DataFrame):
            raise TypeError("X must be a pandas DataFrame.")

        if not hasattr(self.model, "predict_proba"):
            raise ValueError(
                "The loaded model does not support predict_proba."
            )

        X_processed = self.preprocessor.transform(X)
        probabilities = self.model.predict_proba(X_processed)

        classes = self.model.classes_
        proba_df = pd.DataFrame(
            probabilities,
            index=X.index,
            columns=[f"prob_{int(c)}" for c in classes],
        )
        return proba_df

    @classmethod
    def from_files(
        cls,
        model_path: str,
        preprocessor_path: str,
    ) -> "ModelPredictor":
        """Create a predictor from saved model and preprocessor files.

        Args:
            model_path: Path to the saved model file (joblib).
            preprocessor_path: Path to the saved preprocessor file
                (joblib).

        Returns:
            A ModelPredictor instance.
        """
        model = joblib.load(model_path)
        preprocessor = PreprocessingPipeline.load(preprocessor_path)
        return cls(model=model, preprocessor=preprocessor)
