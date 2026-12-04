
"""Integration service connecting FastAPI to the quant engine."""

from functools import lru_cache
from typing import Any

from src.ai.config import AppConfig
from src.ai.decision_engine import DecisionEngine
from src.ai.stock_screener import StockScreener
from src.data.yahoo_provider import YahooFinanceProvider

from backend.app.core.config import (
    create_app_config,
    get_settings,
)


class QuantService:
    """Expose existing quantitative functionality to the API."""

    def __init__(self):
        self.data_provider = YahooFinanceProvider()

    def _build_engine(
        self,
        capital: float | None = None,
    ) -> DecisionEngine:
        config = create_app_config(capital)

        return DecisionEngine(
            data_provider=self.data_provider,
            config=config,
        )

    def analyze_stock(
        self,
        symbol: str,
        trading_style: str = "swing",
        capital: float | None = None,
        portfolio_positions: list | None = None,
    ) -> dict[str, Any]:

        engine = self._build_engine(capital)

        return engine.analyze_stock(
            symbol=symbol,
            trading_style=trading_style,
            capital=capital,
            portfolio_positions=portfolio_positions,
        )

    def screen_stocks(
        self,
        symbols: list[str],
        trading_style: str = "swing",
        capital: float | None = None,
        min_score: float | None = None,
        portfolio_positions: list | None = None,
    ) -> dict[str, Any]:

        engine = self._build_engine(capital)
        screener = StockScreener(engine)

        settings = get_settings()

        return screener.screen(
            symbols=symbols,
            trading_style=trading_style,
            capital=capital,
            min_score=(
                min_score
                if min_score is not None
                else settings.MIN_SCREENING_SCORE
            ),
            portfolio_positions=portfolio_positions,
        )


@lru_cache
def get_quant_service() -> QuantService:
    return QuantService()
