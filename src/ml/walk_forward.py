
"""Walk-forward validation for multi-horizon return forecasting."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from src.ml.forecast_dataset import ForecastDatasetBuilder
from src.ml.forecast_evaluation import ForecastEvaluator
from src.ml.forecaster import MultiHorizonForecaster


class WalkForwardValidator:
    """Evaluate forecasting models across chronological test windows."""

    def __init__(
        self,
        horizons: tuple[int, ...] = (1, 5, 10, 20),
        n_splits: int = 5,
        test_size: float = 0.10,
        min_train_size: int = 60,
    ) -> None:

        if n_splits < 2:
            raise ValueError("n_splits must be at least 2.")

        if not 0 < test_size < 0.5:
            raise ValueError("test_size must be between 0 and 0.5.")

        if min_train_size < 20:
            raise ValueError("min_train_size must be at least 20.")

        self.builder = ForecastDatasetBuilder(horizons)
        self.horizons = self.builder.horizons
        self.n_splits = n_splits
        self.test_size = test_size
        self.min_train_size = min_train_size

    @staticmethod
    def _average_metrics(
        fold_metrics: list[dict[str, Any]],
        section: str,
    ) -> dict[str, Any]:
        """Average available metrics while safely handling None values."""

        metric_names = (
            "mae",
            "rmse",
            "r2",
            "directional_accuracy",
            "directional_coverage",
        )

        averages: dict[str, Any] = {}

        for metric in metric_names:
            values = [
                fold[section].get(metric)
                for fold in fold_metrics
                if fold.get(section, {}).get(metric) is not None
                and np.isfinite(fold[section][metric])
            ]

            averages[metric] = (
                float(np.mean(values))
                if values
                else None
            )

        averages["observations"] = sum(
            fold[section].get("observations", 0)
            for fold in fold_metrics
        )

        return averages

    def evaluate(
        self,
        data: pd.DataFrame,
        model_types: tuple[str, ...] = ("ridge", "random_forest"),
    ) -> dict[str, Any]:
        """Run expanding-window validation for each horizon and model."""

        if not isinstance(data, pd.DataFrame):
            raise TypeError("data must be a pandas DataFrame.")

        if data.empty:
            raise ValueError("Historical data cannot be empty.")

        if not data.index.is_monotonic_increasing:
            raise ValueError("Historical data must be chronologically ordered.")

        if data.index.has_duplicates:
            raise ValueError("Historical data contains duplicate timestamps.")

        if not model_types:
            raise ValueError("At least one model type must be supplied.")

        results: dict[str, Any] = {
            "status": "completed",
            "validation_method": "expanding_window",
            "benchmark": "zero_return",
            "horizons": {},
        }

        for horizon in self.horizons:

            dataset = self.builder.build(data, horizon)

            X = dataset.drop(columns=["target_return"])
            y = dataset["target_return"]

            n = len(dataset)
            test_length = max(1, int(n * self.test_size))

            horizon_results: dict[str, Any] = {}

            for model_type in model_types:

                fold_metrics: list[dict[str, Any]] = []

                for fold in range(self.n_splits):

                    test_end = (
                        n - (self.n_splits - fold - 1) * test_length
                    )

                    test_start = test_end - test_length

                    # Embargo: remove observations immediately before
                    # the test period to prevent overlapping forward
                    # return targets between training and testing.
                    train_end = test_start - horizon

                    if train_end < self.min_train_size or test_start < 0:
                        continue

                    X_train = X.iloc[:train_end]
                    y_train = y.iloc[:train_end]

                    X_test = X.iloc[test_start:test_end]
                    y_test = y.iloc[test_start:test_end]

                    if X_train.empty or X_test.empty:
                        continue

                    if y_train.isna().any() or y_test.isna().any():
                        continue

                    # Create a fresh model for each fold.
                    # Its preprocessing must be fitted only on training data.
                    model = MultiHorizonForecaster._create_model(model_type)

                    model.fit(X_train, y_train)

                    predictions = np.asarray(
                        model.predict(X_test),
                        dtype=float,
                    ).reshape(-1)

                    actual = y_test.to_numpy(dtype=float)

                    metrics = ForecastEvaluator.evaluate(
                        actual,
                        predictions,
                    )

                    # Zero-return benchmark makes no directional prediction.
                    benchmark_predictions = np.zeros(
                        len(y_test),
                        dtype=float,
                    )

                    benchmark_metrics = ForecastEvaluator.evaluate(
                        actual,
                        benchmark_predictions,
                    )

                    fold_metrics.append({
                        "fold": fold + 1,
                        "train_observations": len(X_train),
                        "test_observations": len(X_test),
                        "train_end": str(X_train.index[-1]),
                        "test_start": str(X_test.index[0]),
                        "test_end": str(X_test.index[-1]),
                        "model": metrics,
                        "zero_return_benchmark": benchmark_metrics,
                    })

                if fold_metrics:

                    averages = self._average_metrics(
                        fold_metrics,
                        "model",
                    )

                    benchmark_averages = self._average_metrics(
                        fold_metrics,
                        "zero_return_benchmark",
                    )

                    beats_mae = (
                        averages["mae"] is not None
                        and benchmark_averages["mae"] is not None
                        and averages["mae"] < benchmark_averages["mae"]
                    )

                    beats_rmse = (
                        averages["rmse"] is not None
                        and benchmark_averages["rmse"] is not None
                        and averages["rmse"] < benchmark_averages["rmse"]
                    )

                    horizon_results[model_type] = {
                        "folds": fold_metrics,
                        "average_metrics": averages,
                        "benchmark_average_metrics": benchmark_averages,
                        "beats_benchmark_mae": bool(beats_mae),
                        "beats_benchmark_rmse": bool(beats_rmse),
                        "beats_benchmark": bool(beats_mae and beats_rmse),
                    }

                else:
                    horizon_results[model_type] = {
                        "folds": [],
                        "note": (
                            "Insufficient observations for the requested "
                            "number of validation windows."
                        ),
                    }

            results["horizons"][f"{horizon}_sessions"] = horizon_results

        return results
