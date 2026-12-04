
"""Prediction interface for saved multi-horizon regression models."""

from pathlib import Path
from typing import Any

import pandas as pd

from src.ml.forecaster import MultiHorizonForecaster


class ForecastPredictor:
    """Load saved forecasting models and generate multi-horizon forecasts."""

    DEFAULT_HORIZONS = (1, 5, 10, 20)

    def __init__(
        self,
        model_directory: str | Path | None = None,
        horizons: tuple[int, ...] = DEFAULT_HORIZONS,
    ) -> None:
        project_root = Path(__file__).resolve().parents[2]

        if model_directory is None:
            model_directory = project_root / "models" / "forecasts"

        self.model_directory = Path(model_directory)
        self.horizons = tuple(sorted(set(horizons)))

        if not self.horizons or any(
            not isinstance(h, int) or isinstance(h, bool) or h <= 0
            for h in self.horizons
        ):
            raise ValueError("Horizons must contain positive integers.")

        self.forecaster = MultiHorizonForecaster(
            horizons=self.horizons,
            model_directory=self.model_directory,
        )

        self.loaded_model_count = 0
        self.load_error: str | None = None

        self.load_models()

    def load_models(self) -> int:
        """Load saved model bundles from the configured directory."""

        self.forecaster.models.clear()
        self.loaded_model_count = 0
        self.load_error = None

        if not self.model_directory.exists():
            self.load_error = (
                f"Forecast model directory not found: {self.model_directory}"
            )
            return 0

        try:
            self.loaded_model_count = (
                self.forecaster.load_saved_models(self.model_directory)
            )
        except Exception as exc:
            self.load_error = f"Could not load forecast models: {exc}"
            return 0

        return self.loaded_model_count

    def predict(self, data: pd.DataFrame) -> dict[str, Any]:
        """Generate forecasts for all configured horizons."""

        if not isinstance(data, pd.DataFrame):
            raise TypeError("data must be a pandas DataFrame.")

        if data.empty:
            raise ValueError("Historical data cannot be empty.")

        if self.loaded_model_count == 0:
            forecasts = {
                f"{horizon}_sessions": {
                    "available": False,
                    "note": self.load_error or "No trained models are available.",
                }
                for horizon in self.horizons
            }

            return {
                "available": False,
                "forecast_timestamp": str(data.index[-1]),
                "loaded_model_count": 0,
                "forecasts": forecasts,
                "note": "No saved forecasting models could be loaded.",
            }

        result = self.forecaster.predict(
            data=data,
            horizons=self.horizons,
        )

        result["loaded_model_count"] = self.loaded_model_count
        result["model_directory"] = str(self.model_directory)

        # These values are intentionally not estimated without calibration.
        result["probability_up"] = None
        result["uncertainty"] = None

        return result
