"""Model evaluation utilities for the ML module.

Computes standard classification metrics (accuracy, precision, recall,
F1-score, confusion matrix) for comparing trained models on test data.
"""

from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)


class ModelEvaluator:
    """Evaluates classification model performance.

    Computes standard metrics for binary direction prediction:
    accuracy, precision, recall, F1-score, and confusion matrix.

    Attributes:
        y_true: Ground truth target labels.
        y_pred: Predicted labels.
    """

    VALID_LABELS = {0, 1}

    def __init__(self, y_true: pd.Series, y_pred: pd.Series) -> None:
        """Initialize the evaluator.

        Args:
            y_true: True target labels (0 or 1).
            y_pred: Predicted target labels (0 or 1).

        Raises:
            TypeError: If y_true or y_pred is not a pandas Series.
            ValueError: If either series is empty, if indexes do not match
                exactly, or if labels are not binary (0 and 1).
        """
        if not isinstance(y_true, pd.Series):
            raise TypeError("y_true must be a pandas Series.")
        if not isinstance(y_pred, pd.Series):
            raise TypeError("y_pred must be a pandas Series.")
        if len(y_true) == 0:
            raise ValueError("y_true cannot be empty.")
        if len(y_pred) == 0:
            raise ValueError("y_pred cannot be empty.")

        # Reject missing values in both series before calculating metrics.
        if y_true.isna().any():
            bad_idx = y_true.index[y_true.isna()].tolist()
            raise ValueError(
                f"y_true contains missing values at indexes: {bad_idx}. "
                "All target labels must be present for evaluation."
            )
        if y_pred.isna().any():
            bad_idx = y_pred.index[y_pred.isna()].tolist()
            raise ValueError(
                f"y_pred contains missing values at indexes: {bad_idx}. "
                "All predicted labels must be present for evaluation."
            )

        # Require identical indexes -- do not silently discard observations.
        if not y_true.index.equals(y_pred.index):
            raise ValueError(
                "y_true and y_pred must have identical indexes. "
                "Do not align or discard observations."
            )

        # Validate binary labels in y_true.
        true_labels = set(y_true.dropna().unique())
        if not true_labels.issubset(self.VALID_LABELS):
            raise ValueError(
                f"y_true contains labels outside {{0, 1}}: "
                f"{true_labels - self.VALID_LABELS}."
            )

        # Validate binary labels in y_pred.
        pred_labels = set(y_pred.dropna().unique())
        if not pred_labels.issubset(self.VALID_LABELS):
            raise ValueError(
                f"y_pred contains labels outside {{0, 1}}: "
                f"{pred_labels - self.VALID_LABELS}."
            )

        self.y_true = y_true
        self.y_pred = y_pred

    def accuracy(self) -> float:
        """Calculate accuracy score.

        Returns:
            Fraction of correct predictions.
        """
        return float(accuracy_score(self.y_true, self.y_pred))

    def precision(self, pos_label: int = 1) -> float:
        """Calculate precision score.

        Args:
            pos_label: The label to treat as positive (default 1 = up).

        Returns:
            Precision score.
        """
        return float(
            precision_score(self.y_true, self.y_pred, pos_label=pos_label, zero_division=0)
        )

    def recall(self, pos_label: int = 1) -> float:
        """Calculate recall score.

        Args:
            pos_label: The label to treat as positive (default 1 = up).

        Returns:
            Recall score.
        """
        return float(
            recall_score(self.y_true, self.y_pred, pos_label=pos_label, zero_division=0)
        )

    def f1(self, pos_label: int = 1) -> float:
        """Calculate F1-score.

        Args:
            pos_label: The label to treat as positive (default 1 = up).

        Returns:
            F1-score.
        """
        return float(
            f1_score(self.y_true, self.y_pred, pos_label=pos_label, zero_division=0)
        )

    def confusion_matrix(self) -> np.ndarray:
        """Calculate the confusion matrix.

        Returns:
            2x2 numpy array with rows as true labels and columns as
            predicted labels.
        """
        return confusion_matrix(self.y_true, self.y_pred, labels=[0, 1])

    def all_metrics(self, pos_label: int = 1) -> dict[str, float]:
        """Compute all metrics at once.

        Args:
            pos_label: The label to treat as positive (default 1 = up).

        Returns:
            Dictionary with accuracy, precision, recall, and f1.
        """
        return {
            "accuracy": self.accuracy(),
            "precision": self.precision(pos_label=pos_label),
            "recall": self.recall(pos_label=pos_label),
            "f1": self.f1(pos_label=pos_label),
        }

    @staticmethod
    def compare_models(
        results: dict[str, dict[str, float]],
    ) -> pd.DataFrame:
        """Compare evaluation results across multiple models.

        Args:
            results: Dictionary mapping model names to metric dictionaries
                (as returned by ``all_metrics()``).

        Returns:
            DataFrame with models as rows and metrics as columns, sorted
            by F1-score descending.
        """
        df = pd.DataFrame(results).T
        if "f1" in df.columns:
            df = df.sort_values("f1", ascending=False)
        return df
