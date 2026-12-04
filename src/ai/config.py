"""Application configuration for the AI Quant Trading Copilot.

Provides configuration for Ollama (Nemotron model), stock screening,
trading styles, risk parameters and AI generation settings. Capital and
risk parameters are optional and remain unset until explicitly configured.

No personal trading capital is hardcoded.
"""

from dataclasses import dataclass, field


@dataclass
class OllamaConfig:
    """Configuration for the Ollama AI server."""

    base_url: str = "http://localhost:11434"
    model: str = "nemotron"
    timeout_seconds: float = 60.0
    temperature: float = 0.3
    max_tokens: int = 2000

    def __post_init__(self) -> None:
        if not self.base_url:
            raise ValueError("base_url must not be empty.")
        if not self.model:
            raise ValueError("model must not be empty.")
        if self.timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive.")
        if not 0.0 <= self.temperature <= 2.0:
            raise ValueError("temperature must be between 0.0 and 2.0.")
        if self.max_tokens <= 0:
            raise ValueError("max_tokens must be positive.")


@dataclass
class ScreeningConfig:
    """Configuration for stock universe screening."""

    min_volume: int = 100000
    min_price: float = 10.0
    max_price: float | None = None
    min_market_cap: float | None = None
    min_volatility: float = 0.01
    max_volatility: float = 0.10
    require_positive_volume: bool = True
    require_valid_ohlcv: bool = True
    max_stocks_to_screen: int = 500

    def __post_init__(self) -> None:
        if self.min_volume < 0:
            raise ValueError("min_volume must be non-negative.")
        if self.min_price < 0:
            raise ValueError("min_price must be non-negative.")
        if self.max_price is not None and self.max_price <= 0:
            raise ValueError("max_price must be positive.")
        if self.min_volatility < 0:
            raise ValueError("min_volatility must be non-negative.")
        if self.max_volatility <= 0:
            raise ValueError("max_volatility must be positive.")
        if self.min_volatility >= self.max_volatility:
            raise ValueError("min_volatility must be less than max_volatility.")
        if self.max_stocks_to_screen <= 0:
            raise ValueError("max_stocks_to_screen must be positive.")


@dataclass
class TradingStyleConfig:
    """Configuration for trading styles."""

    swing: dict = field(
        default_factory=lambda: {
            "fast_sma": 10,
            "slow_sma": 30,
            "rsi_window": 14,
            "atr_window": 14,
            "atr_multiplier": 2.0,
            "holding_period_days": 5,
        }
    )
    intraday: dict = field(
        default_factory=lambda: {
            "fast_sma": 5,
            "slow_sma": 15,
            "rsi_window": 14,
            "atr_window": 14,
            "atr_multiplier": 1.5,
            "holding_period_days": 1,
        }
    )
    positional: dict = field(
        default_factory=lambda: {
            "fast_sma": 20,
            "slow_sma": 50,
            "rsi_window": 14,
            "atr_window": 14,
            "atr_multiplier": 2.5,
            "holding_period_days": 20,
        }
    )


@dataclass
class RiskConfig:
    """Optional risk configuration. Capital remains unset until configured."""

    initial_capital: float | None = None
    risk_percentage: float = 0.02
    max_position_weight: float = 0.10
    max_total_exposure: float = 0.80
    max_allocation_per_stock: float = 0.10
    min_risk_reward_ratio: float = 1.5
    max_risk_reward_ratio: float = 5.0
    default_stop_percentage: float = 0.05
    default_target_ratio: float = 2.0

    def __post_init__(self) -> None:
        if self.initial_capital is not None:
            if not isinstance(self.initial_capital, (int, float)) or isinstance(
                self.initial_capital, bool
            ):
                raise TypeError("initial_capital must be a numeric value.")
            if self.initial_capital <= 0:
                raise ValueError("initial_capital must be positive.")
        if not 0 < self.risk_percentage < 1:
            raise ValueError("risk_percentage must be between 0 and 1 exclusive.")
        if not 0 < self.max_position_weight < 1:
            raise ValueError("max_position_weight must be between 0 and 1 exclusive.")
        if not 0 < self.max_total_exposure <= 1:
            raise ValueError("max_total_exposure must be between 0 and 1 inclusive.")
        if not 0 < self.max_allocation_per_stock < 1:
            raise ValueError(
                "max_allocation_per_stock must be between 0 and 1 exclusive."
            )
        if self.min_risk_reward_ratio <= 0:
            raise ValueError("min_risk_reward_ratio must be positive.")
        if self.max_risk_reward_ratio <= self.min_risk_reward_ratio:
            raise ValueError(
                "max_risk_reward_ratio must be greater than min_risk_reward_ratio."
            )
        if not 0 < self.default_stop_percentage < 1:
            raise ValueError("default_stop_percentage must be between 0 and 1 exclusive.")
        if self.default_target_ratio <= 0:
            raise ValueError("default_target_ratio must be positive.")


@dataclass
class AppConfig:
    """Top-level application configuration for the AI Quant Trading Copilot.

    Attributes:
        ollama: Ollama server and model configuration.
        screening: Stock universe screening configuration.
        trading_styles: Trading style parameters (swing, intraday, positional).
        risk: Optional risk and capital configuration.
    """

    ollama: OllamaConfig = field(default_factory=OllamaConfig)
    screening: ScreeningConfig = field(default_factory=ScreeningConfig)
    trading_styles: TradingStyleConfig = field(default_factory=TradingStyleConfig)
    risk: RiskConfig = field(default_factory=RiskConfig)

    def has_capital(self) -> bool:
        """Return True if initial capital has been configured."""
        return self.risk.initial_capital is not None

    def set_capital(self, capital: float) -> None:
        """Set initial trading capital.

        Args:
            capital: Starting portfolio value in currency units. Must be
                finite, numeric and positive.

        Raises:
            TypeError: If capital is not a real number.
            ValueError: If capital is not positive or finite.
        """
        import math

        if not isinstance(capital, (int, float)) or isinstance(capital, bool):
            raise TypeError("capital must be a numeric value.")
        if not math.isfinite(capital):
            raise ValueError("capital must be a finite numeric value.")
        if capital <= 0:
            raise ValueError("capital must be positive.")
        self.risk.initial_capital = float(capital)
