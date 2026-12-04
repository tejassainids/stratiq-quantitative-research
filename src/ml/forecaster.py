
"""Multi-horizon regression forecasting for financial returns."""

from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from src.ml.forecast_dataset import ForecastDatasetBuilder
from src.ml.forecast_evaluation import ForecastEvaluator


class MultiHorizonForecaster:
    """Train and generate forecasts for multiple trading-session horizons."""

    SUPPORTED_MODELS = ("ridge", "random_forest")

    def __init__(
        self,
        horizons: tuple[int, ...] = (1, 3, 5, 10, 15, 20, 30, 60),
        model_directory: str | Path = "models/forecasts",
    ) -> None:
        self.builder = ForecastDatasetBuilder(horizons)
        self.horizons = self.builder.horizons
        self.model_directory = Path(model_directory)
        self.models: dict[tuple[int, str], dict[str, Any]] = {}

    @staticmethod
    def _create_model(model_type: str) -> Pipeline:
        """Create a preprocessing and regression pipeline."""
        if model_type == "ridge":
            estimator = Ridge(alpha=1.0)

        elif model_type == "random_forest":
            estimator = RandomForestRegressor(
                n_estimators=300,
                max_depth=8,
                min_samples_leaf=5,
                random_state=42,
                n_jobs=-1,
            )

        else:
            raise ValueError(
                f"Unsupported model: {model_type}. "
                f"Choose from {MultiHorizonForecaster.SUPPORTED_MODELS}."
            )

        return Pipeline(
            steps=[
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", StandardScaler()),
                ("regressor", estimator),
            ]
        )

    def train(
        self,
        data: pd.DataFrame,
        model_types: tuple[str, ...] = ("ridge", "random_forest"),
        test_size: float = 0.20,
    ) -> dict[str, Any]:
        """Train, evaluate and save models for every configured horizon.

        Evaluation uses a chronological holdout with an embargo.
        Production models are subsequently refitted on all labelled data.
        """
        if not model_types:
            raise ValueError("At least one model type must be selected.")

        if len(set(model_types)) != len(model_types):
            raise ValueError("Duplicate model types are not allowed.")

        unsupported = set(model_types).difference(self.SUPPORTED_MODELS)
        if unsupported:
            raise ValueError(f"Unsupported model types: {sorted(unsupported)}")

        self.model_directory.mkdir(parents=True, exist_ok=True)

        summary: dict[str, Any] = {
            "status": "completed",
            "horizons": {},
        }

        for horizon in self.horizons:
            dataset = self.builder.build(data, horizon)

            split = self.builder.chronological_split(
                dataset=dataset,
                horizon=horizon,
                test_size=test_size,
            )

            X_train = split["X_train"]
            X_test = split["X_test"]
            y_train = split["y_train"]
            y_test = split["y_test"]

            horizon_results: dict[str, Any] = {}

            for model_type in model_types:
                # Train on the training partition only.
                evaluation_model = self._create_model(model_type)
                evaluation_model.fit(X_train, y_train)

                test_predictions = evaluation_model.predict(X_test)

                metrics = ForecastEvaluator.evaluate(
                    y_test,
                    test_predictions,
                )

                # Refit a separate production model on all labelled data.
                production_model = self._create_model(model_type)
                production_model.fit(
                    dataset[split["feature_columns"]],
                    dataset[self.builder.TARGET_COLUMN],
                )

                bundle = {
                    "version": 1,
                    "horizon": horizon,
                    "model_type": model_type,
                    "model": production_model,
                    "feature_columns": split["feature_columns"],
                    "metrics": metrics,
                    "train_start": split["train_start"],
                    "train_end": split["train_end"],
                    "test_start": split["test_start"],
                    "test_end": split["test_end"],
                    "embargo_rows": split["embargo_rows"],
                    "training_observations": int(len(dataset)),
                }

                filename = (
                    f"forecast_{model_type}_{horizon}d.joblib"
                )
                model_path = self.model_directory / filename

                joblib.dump(bundle, model_path)

                self.models[(horizon, model_type)] = bundle

                horizon_results[model_type] = {
                    "metrics": metrics,
                    "model_path": str(model_path),
                    "training_observations": len(dataset),
                    "embargo_rows": split["embargo_rows"],
                }

            # Select the model with the lowest holdout MAE.
            best_model = min(
                horizon_results,
                key=lambda name: horizon_results[name]["metrics"]["mae"],
            )

            summary["horizons"][f"{horizon}_sessions"] = {
                "models": horizon_results,
                "selected_model": best_model,
            }

        return summary

    def load_saved_models(
        self,
        directory: str | Path | None = None,
    ) -> int:
        """Load previously trained forecast model bundles."""
        folder = Path(directory) if directory else self.model_directory

        if not folder.exists():
            raise FileNotFoundError(
                f"Forecast model directory not found: {folder}"
            )

        loaded = 0

        for path in folder.glob("forecast_*.joblib"):
            bundle = joblib.load(path)

            if not isinstance(bundle, dict):
                continue

            horizon = bundle.get("horizon")
            model_type = bundle.get("model_type")

            if horizon not in self.horizons:
                continue

            if model_type not in self.SUPPORTED_MODELS:
                continue

            required = {"model", "feature_columns", "metrics"}
            if not required.issubset(bundle):
                continue

            self.models[(horizon, model_type)] = bundle
            loaded += 1

        return loaded

    def predict(
        self,
        data: pd.DataFrame,
        horizons: tuple[int, ...] | None = None,
    ) -> dict[str, Any]:
        """Generate forecasts using the best available model per horizon.

        Predicted prices are derived from the predicted return and latest
        closing price. They are estimates, not guaranteed future prices.
        """
        requested = horizons if horizons is not None else self.horizons

        if not requested:
            raise ValueError("At least one forecast horizon is required.")

        if len(set(requested)) != len(requested):
            raise ValueError("Duplicate forecast horizons are not allowed.")

        invalid = set(requested).difference(self.horizons)
        if invalid:
            raise ValueError(f"Unsupported horizons: {sorted(invalid)}")

        features = self.builder.build_features(data)
        latest_features = features.iloc[[-1]].copy()

        close = float(data["Close"].iloc[-1])

        if not np.isfinite(close) or close <= 0:
            raise ValueError("Latest closing price must be finite and positive.")

        if latest_features.isna().all(axis=None):
            raise ValueError("Latest feature row contains no usable values.")

        forecasts: dict[str, Any] = {}

        for horizon in requested:
            candidates = [
                bundle
                for (stored_horizon, _), bundle in self.models.items()
                if stored_horizon == horizon
            ]

            if not candidates:
                forecasts[f"{horizon}_sessions"] = {
                    "available": False,
                    "note": "No trained model is loaded for this horizon.",
                }
                continue

            selected = min(
                candidates,
                key=lambda bundle: bundle["metrics"]["mae"],
            )

            model = selected["model"]
            feature_columns = selected["feature_columns"]

            missing = set(feature_columns).difference(latest_features.columns)
            if missing:
                forecasts[f"{horizon}_sessions"] = {
                    "available": False,
                    "note": f"Missing model features: {sorted(missing)}",
                }
                continue

            X = latest_features[feature_columns]
            predicted_return = float(model.predict(X)[0])

            if not np.isfinite(predicted_return):
                forecasts[f"{horizon}_sessions"] = {
                    "available": False,
                    "note": "Model produced a non-finite forecast.",
                }
                continue

            predicted_price = close * (1.0 + predicted_return)

            forecasts[f"{horizon}_sessions"] = {
                "available": True,
                "horizon_sessions": horizon,
                "current_close": close,
                "predicted_return": predicted_return,
                "predicted_return_pct": predicted_return * 100.0,
                "predicted_price": float(predicted_price),
                "model": selected["model_type"],
                "validation_metrics": selected["metrics"],
                "validation_period": {
                    "start": selected["test_start"],
                    "end": selected["test_end"],
                },
                "uncertainty": None,
                "note": (
                    "Regression estimate based on historical data. "
                    "Not a guaranteed future price."
                ),
            }

        return {
            "available": any(
                item.get("available", False)
                for item in forecasts.values()
            ),
            "forecast_timestamp": str(data.index[-1]),
            "forecasts": forecasts,
        }
