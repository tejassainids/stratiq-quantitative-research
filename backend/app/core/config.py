
"""Application configuration for AI Quant Terminal."""

import os
from functools import lru_cache

from src.ai.config import AppConfig


class Settings:
    APP_NAME = "AI Quant Terminal"
    API_VERSION = "v1"

    DEFAULT_CAPITAL = float(
        os.getenv("DEFAULT_CAPITAL", "25000")
    )

    DEFAULT_TRADING_STYLE = os.getenv(
        "DEFAULT_TRADING_STYLE", "swing"
    )

    MAX_SCREENING_SYMBOLS = int(
        os.getenv("MAX_SCREENING_SYMBOLS", "100")
    )

    MIN_SCREENING_SCORE = float(
        os.getenv("MIN_SCREENING_SCORE", "0")
    )


@lru_cache
def get_settings():
    return Settings()


def create_app_config(capital: float | None = None) -> AppConfig:
    """Create an isolated quant-engine configuration."""

    config = AppConfig()

    effective_capital = (
        capital if capital is not None
        else get_settings().DEFAULT_CAPITAL
    )

    config.set_capital(effective_capital)

    return config
