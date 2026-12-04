
"""Evaluation utilities for multi-horizon return forecasting."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score,
)


class ForecastEvaluator:
    """Evaluate regression forecasts using financial performance metrics."""

    @staticmethod
    def evaluate(
        actual: pd.Series | np.ndarray,
        predicted: pd.Series | np.ndarray,
    ) -> dict[str, Any]:
        """Calculate regression and directional evaluation metrics.

        Neutral predictions (exactly zero) are excluded from directional
        accuracy because they do not express an upward or downward view.
        They remain included in MAE and RMSE.
        """

        actual_values = np.asarray(actual, dtype=float).reshape(-1)
        predicted_values = np.asarray(predicted, dtype=float).reshape(-1)

        if len(actual_values) != len(predicted_values):
            raise ValueError("Actual and predicted lengths must match.")

        if len(actual_values) == 0:
            raise ValueError("Cannot evaluate empty predictions.")

        if not (
            np.isfinite(actual_values).all()
            and np.isfinite(predicted_values).all()
        ):
            raise ValueError("Evaluation values must be finite.")

        mae = float(
            mean_absolute_error(actual_values, predicted_values)
        )

        rmse = float(
            np.sqrt(
                mean_squared_error(actual_values, predicted_values)
            )
        )

        r2 = (
            float(r2_score(actual_values, predicted_values))
            if len(actual_values) >= 2
            else None
        )

        # Neutral predictions do not count as directional calls.
        directional_mask = (
            (actual_values != 0)
            & (predicted_values != 0)
        )

        directional_observations = int(directional_mask.sum())

        directional_coverage = float(
            np.mean(predicted_values != 0)
        )

        if directional_observations > 0:
            directional_accuracy = float(
                np.mean(
                    np.sign(actual_values[directional_mask])
                    == np.sign(predicted_values[directional_mask])
                )
            )
        else:
            directional_accuracy = None

        return {
            "observations": int(len(actual_values)),
            "mae": mae,
            "rmse": rmse,
            "r2": r2,
            "directional_accuracy": directional_accuracy,
            "directional_coverage": directional_coverage,
            "directional_observations": directional_observations,
            "mean_actual_return": float(np.mean(actual_values)),
            "mean_predicted_return": float(np.mean(predicted_values)),
        }

    @staticmethod
    def compare_models(
        actual: pd.Series | np.ndarray,
        predictions: dict[str, pd.Series | np.ndarray],
    ) -> dict[str, dict[str, Any]]:
        """Evaluate multiple forecasting models and rank by MAE."""

        if not predictions:
            raise ValueError("At least one model prediction is required.")

        results = {}

        for model_name, predicted in predictions.items():
            results[model_name] = ForecastEvaluator.evaluate(
                actual=actual,
                predicted=predicted,
            )

        return dict(
            sorted(
                results.items(),
                key=lambda item: item[1]["mae"],
            )
        )

    @staticmethod
    def compare_with_benchmark(
        actual: pd.Series | np.ndarray,
        predicted: pd.Series | np.ndarray,
        benchmark: pd.Series | np.ndarray | None = None,
    ) -> dict[str, Any]:
        """Compare a model against a zero-return or supplied benchmark."""

        actual_values = np.asarray(actual, dtype=float).reshape(-1)
        predicted_values = np.asarray(predicted, dtype=float).reshape(-1)

        if benchmark is None:
            benchmark_values = np.zeros_like(actual_values)
        else:
            benchmark_values = np.asarray(
                benchmark,
                dtype=float,
            ).reshape(-1)

        if len(actual_values) != len(predicted_values):
            raise ValueError("Actual and predicted lengths must match.")

        if len(actual_values) != len(benchmark_values):
            raise ValueError("Benchmark and actual lengths must match.")

        model_metrics = ForecastEvaluator.evaluate(
            actual_values,
            predicted_values,
        )

        benchmark_metrics = ForecastEvaluator.evaluate(
            actual_values,
            benchmark_values,
        )

        return {
            "model": model_metrics,
            "benchmark": benchmark_metrics,
            "beats_benchmark_mae": (
                model_metrics["mae"] < benchmark_metrics["mae"]
            ),
            "beats_benchmark_rmse": (
                model_metrics["rmse"] < benchmark_metrics["rmse"]
            ),
            "beats_benchmark": (
                model_metrics["mae"] < benchmark_metrics["mae"]
                and model_metrics["rmse"] < benchmark_metrics["rmse"]
            ),
        }
