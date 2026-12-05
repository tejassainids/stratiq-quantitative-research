
"""Central decision engine for AI Quant Trading."""

from copy import deepcopy
import math
from typing import Any

from src.ai.context_builder import ContextBuilder
from src.ai.trade_idea_generator import TradeIdeaGenerator
from src.ai.trade_ranker import TradeRanker
from src.ai.risk_controller import RiskController
from src.risk.position_sizing import PositionSizer


class DecisionEngine:
    """Build context, generate ideas, validate and rank opportunities."""

    SUPPORTED_STYLES = ("swing", "intraday", "positional")

    def __init__(self, data_provider=None, config=None):
        self.config = config

        if data_provider is None:
            # Default provider for the main application is selected via the
            # MARKET_DATA_PROVIDER environment variable (default: ANGELONE).
            # Explicit dependency injection is preserved when a provider is
            # supplied directly.
            from src.data.provider_factory import create_provider

            data_provider = create_provider()

        self.context_builder = ContextBuilder(
            data_provider=data_provider,
            config=config,
        )

        self.ranker = TradeRanker(config=config)

    @staticmethod
    def _get(obj: Any, key: str, default=None):
        if isinstance(obj, dict):
            return obj.get(key, default)

        return getattr(obj, key, default)

    @staticmethod
    def _set(obj: Any, key: str, value: Any) -> None:
        if isinstance(obj, dict):
            obj[key] = value
        else:
            setattr(obj, key, value)

    def _config_with_capital(self, capital):
        """Create an isolated config copy with the effective capital."""

        if self.config is None:
            return None

        config = deepcopy(self.config)
        risk = self._get(config, "risk")

        if risk is None:
            raise ValueError("Risk configuration is missing.")

        self._set(risk, "initial_capital", capital)

        return config

    def _effective_capital(self, capital, config):
        """Resolve caller capital first, otherwise configured capital."""

        if capital is not None:
            try:
                value = float(capital)
            except (TypeError, ValueError):
                raise ValueError("Capital must be a valid number.")

            if not math.isfinite(value) or value <= 0:
                raise ValueError(
                    "Capital must be positive and finite."
                )

            return value

        risk = self._get(config, "risk", {})
        configured = self._get(risk, "initial_capital")

        if configured is None:
            return None

        try:
            value = float(configured)
        except (TypeError, ValueError):
            raise ValueError("Configured capital is invalid.")

        if not math.isfinite(value) or value <= 0:
            raise ValueError("Configured capital must be positive.")

        return value

    def _apply_portfolio_risk_validation(
        self,
        idea,
        context,
        config,
        capital,
        portfolio_positions=None,
    ):
        """Recalculate sizing and independently validate the proposal."""

        if idea.get("recommendation") != "enter":
            return idea

        def reject(message):
            idea["recommendation"] = "no_trade"
            idea["risk_limit_valid"] = False
            idea.setdefault("warnings", []).append(message)
            return idea

        if capital is None:
            return reject(
                "No valid trading capital is available."
            )

        entry = idea.get("entry_price")
        stop = idea.get("stop_loss")
        target = idea.get("target_1")

        if entry is None or stop is None or target is None:
            return reject(
                "Entry, stop-loss or target is missing."
            )

        try:
            entry = float(entry)
            stop = float(stop)
            target = float(target)

            if not all(
                math.isfinite(value)
                for value in (entry, stop, target)
            ):
                raise ValueError(
                    "Entry, stop-loss and target must be finite."
                )

            if entry <= 0 or stop <= 0 or target <= entry:
                raise ValueError(
                    "Invalid long-position entry, stop-loss or target."
                )

            if stop >= entry:
                raise ValueError(
                    "Long-position stop-loss must be below entry."
                )

        except (TypeError, ValueError) as exc:
            return reject(f"Invalid trade prices: {exc}")

        risk_config = self._get(config, "risk", {})

        risk_percentage = self._get(
            risk_config,
            "risk_percentage",
            0.02,
        )

        max_allocation = self._get(
            risk_config,
            "max_allocation_per_stock",
            0.10,
        )

        try:
            risk_percentage = float(risk_percentage)
            max_allocation = float(max_allocation)

            if risk_percentage > 1:
                risk_percentage /= 100.0

            if max_allocation > 1:
                max_allocation /= 100.0

            if (
                not math.isfinite(risk_percentage)
                or not math.isfinite(max_allocation)
                or risk_percentage <= 0
                or max_allocation <= 0
                or risk_percentage > 1
                or max_allocation > 1
            ):
                raise ValueError(
                    "Invalid risk or allocation settings."
                )

            sizer = PositionSizer(
                equity=capital,
                risk_percentage=risk_percentage,
                max_position_value=capital * max_allocation,
            )

            quantity = sizer.calculate_quantity(
                entry,
                stop,
            )

        except (ValueError, TypeError, ZeroDivisionError) as exc:
            return reject(f"Position sizing failed: {exc}")

        if quantity is None or quantity <= 0:
            return reject(
                "Position size is zero. Trade rejected."
            )

        position_value = entry * quantity
        max_loss = (entry - stop) * quantity

        idea.update({
            "quantity": int(quantity),
            "position_value": round(position_value, 2),
            "max_loss": round(max_loss, 2),
        })

        trade = {
            "symbol": idea["symbol"],
            "direction": idea["direction"],
            "position_type": idea["position_type"],
            "entry_price": entry,
            "stop_loss": stop,
            "target_1": target,
            "quantity": int(quantity),
        }

        try:
            validation = RiskController(
                config=config
            ).validate_trade(
                trade=trade,
                context=context,
                portfolio_positions=portfolio_positions,
                capital=capital,
            )

        except Exception as exc:
            return reject(
                f"Independent risk validation failed: {exc}"
            )

        approved = bool(validation.get("approved", False))

        idea["risk_validation"] = validation
        idea["risk_limit_valid"] = approved

        if not approved:
            idea["recommendation"] = "no_trade"
            idea.setdefault("warnings", []).extend(
                validation.get("violations", [])
            )
            idea["warnings"].append(
                "Independent portfolio risk validation rejected this trade."
            )
        else:
            idea["recommendation"] = "enter"

        return idea

    def analyze_stock(
        self,
        symbol: str,
        trading_style: str = "swing",
        capital: float | None = None,
        portfolio_positions: list | None = None,
    ) -> dict:
        """Analyze one stock and return its decision and ranking."""

        if trading_style not in self.SUPPORTED_STYLES:
            return {
                "symbol": symbol,
                "trading_style": trading_style,
                "decision": "NO TRADE",
                "error": (
                    f"Unsupported trading style: {trading_style}. "
                    f"Supported styles: {self.SUPPORTED_STYLES}"
                ),
            }

        try:
            effective_capital = self._effective_capital(
                capital,
                self.config,
            )

            effective_config = self._config_with_capital(
                effective_capital
            )

        except (ValueError, TypeError) as exc:
            return {
                "symbol": symbol,
                "trading_style": trading_style,
                "decision": "NO TRADE",
                "error": str(exc),
            }

        # IMPORTANT: Pass the selected style into context generation.
        try:
            context = self.context_builder.build_full_context(
                symbol,
                capital=effective_capital,
                trading_style=trading_style,
            )

        except Exception as exc:
            return {
                "symbol": symbol,
                "trading_style": trading_style,
                "decision": "NO TRADE",
                "error": f"Context generation failed: {exc}",
            }

        if not isinstance(context, dict):
            return {
                "symbol": symbol,
                "trading_style": trading_style,
                "decision": "NO TRADE",
                "error": "Context generation failed.",
            }

        if context.get("errors") and (
            context.get("data_quality") != "valid"
            or context.get("data_freshness") not in (
                "current",
                "recent",
            )
        ):
            return {
                "symbol": symbol,
                "trading_style": trading_style,
                "decision": "NO TRADE",
                "context": context,
                "error": "Market context failed mandatory validation.",
                "timestamp": context.get("analysis_timestamp"),
                "capital_used": effective_capital,
            }

        try:
            generator = TradeIdeaGenerator(
                context=context,
                config=effective_config,
            )

            idea = generator.generate_trade_idea(
                symbol=symbol,
                trading_style=trading_style,
            )

        except Exception as exc:
            return {
                "symbol": symbol,
                "trading_style": trading_style,
                "decision": "NO TRADE",
                "context": context,
                "error": f"Trade idea generation failed: {exc}",
                "timestamp": context.get("analysis_timestamp"),
                "capital_used": effective_capital,
            }

        if not isinstance(idea, dict):
            return {
                "symbol": symbol,
                "trading_style": trading_style,
                "decision": "NO TRADE",
                "context": context,
                "error": "Trade idea generator returned an invalid result.",
                "timestamp": context.get("analysis_timestamp"),
                "capital_used": effective_capital,
            }

        # Apply independent portfolio-level risk validation.
        idea = self._apply_portfolio_risk_validation(
            idea=idea,
            context=context,
            config=effective_config,
            capital=effective_capital,
            portfolio_positions=portfolio_positions,
        )

        # Rank only after final risk validation.
        try:
            ranking = self.ranker.rank_trade(idea)

            if not isinstance(ranking, dict):
                raise TypeError(
                    "TradeRanker returned an invalid result."
                )

        except Exception as exc:
            ranking = {
                "symbol": symbol,
                "score": None,
                "eligible": False,
                "decision": "NO TRADE",
                "risk_approved": False,
                "error": str(exc),
            }

        risk_approved = bool(
            idea.get("risk_limit_valid", False)
            and (idea.get("risk_validation") or {}).get(
                "approved", False
            )
        )

        eligible = bool(
            ranking.get("eligible", False)
            and idea.get("recommendation") == "enter"
            and risk_approved
        )

        decision = (
            "TRADE CANDIDATE"
            if eligible
            else "NO TRADE"
        )

        if not eligible:
            ranking["eligible"] = False
            ranking["decision"] = "NO TRADE"

        return {
            "symbol": symbol,
            "trading_style": trading_style,
            "decision": decision,
            "context": context,
            "trade_idea": idea,
            "ranking": ranking,
            "timestamp": context.get("analysis_timestamp"),
            "capital_used": effective_capital,
        }

    def analyze_universe(
        self,
        symbols: list[str],
        trading_style: str = "swing",
        capital: float | None = None,
        portfolio_positions: list | None = None,
    ) -> list[dict]:
        """Analyze and rank a list of stocks."""

        if not isinstance(symbols, (list, tuple)):
            raise ValueError("Symbols must be supplied as a list.")

        results = []

        for symbol in symbols:
            try:
                result = self.analyze_stock(
                    symbol=symbol,
                    trading_style=trading_style,
                    capital=capital,
                    portfolio_positions=portfolio_positions,
                )

                results.append(result)

            except Exception as exc:
                results.append({
                    "symbol": symbol,
                    "trading_style": trading_style,
                    "decision": "NO TRADE",
                    "error": str(exc),
                })

        return sorted(
            results,
            key=lambda item: (
                item.get("ranking", {}).get("score") or 0
            ),
            reverse=True,
        )
