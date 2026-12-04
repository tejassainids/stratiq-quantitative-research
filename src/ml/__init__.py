"""Machine learning module for the AI Quant Trading System.

This module provides tools for building, training, evaluating, and deploying
machine learning models that predict the next trading session's direction
(up/down) for Indian NSE stocks.

Public API:
    FeatureGenerator: Generate ML features from OHLCV data.
    DatasetBuilder: Construct feature matrix and target labels.
    PreprocessingPipeline: Handle missing values and feature scaling.
    ModelTrainer: Train and save ML models.
    ModelPredictor: Load trained models and generate predictions.
    ModelEvaluator: Evaluate classification performance.
"""

from src.ml.dataset import DatasetBuilder
from src.ml.evaluation import ModelEvaluator
from src.ml.features import FeatureGenerator
from src.ml.preprocessing import PreprocessingPipeline
from src.ml.predictor import ModelPredictor
from src.ml.trainer import ModelTrainer
from src.ml.forecast_dataset import ForecastDatasetBuilder
from src.ml.forecast_evaluation import ForecastEvaluator
from src.ml.forecaster import MultiHorizonForecaster

__all__ = [
    "DatasetBuilder",
    "FeatureGenerator",
    "ModelEvaluator",
    "ModelPredictor",
    "ModelTrainer",
    "PreprocessingPipeline",
]
