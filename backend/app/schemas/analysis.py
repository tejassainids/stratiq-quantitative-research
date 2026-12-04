
"""Request schemas for quantitative analysis."""

from typing import Literal

from pydantic import BaseModel, Field, field_validator


TradingStyle = Literal["swing", "intraday", "positional"]


class AnalysisRequest(BaseModel):
    symbol: str = Field(
        min_length=1,
        max_length=30,
    )

    trading_style: TradingStyle = "swing"

    capital: float | None = Field(
        default=None,
        gt=0,
        allow_inf_nan=False,
    )

    portfolio_positions: list[dict] | None = None

    @field_validator("symbol")
    @classmethod
    def normalize_symbol(cls, value: str) -> str:
        return value.strip().upper()


class ScreeningRequest(BaseModel):
    symbols: list[str] = Field(
        min_length=1,
        max_length=100,
    )

    trading_style: TradingStyle = "swing"

    capital: float | None = Field(
        default=None,
        gt=0,
        allow_inf_nan=False,
    )

    min_score: float = Field(
        default=0,
        ge=0,
        allow_inf_nan=False,
    )

    portfolio_positions: list[dict] | None = None

    @field_validator("symbols")
    @classmethod
    def normalize_symbols(cls, values: list[str]) -> list[str]:
        cleaned = list(
            dict.fromkeys(
                value.strip().upper()
                for value in values
                if value.strip()
            )
        )

        if not cleaned:
            raise ValueError("At least one valid symbol is required.")

        return cleaned
