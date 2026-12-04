
"""Risk-gated trade idea generator for AI Quant Trading."""

from typing import Any
import math

from src.ai.risk_controller import RiskController
from src.risk.position_sizing import PositionSizer
from src.risk.risk_reward import RiskRewardCalculator
from src.risk.stop_loss import StopLossCalculator


class TradeIdeaGenerator:
    """Generate long-only trade proposals and validate them independently."""

    def __init__(self, context: dict, config: Any):
        self.context = context or {}
        self.config = config
        self.risk_controller = RiskController(config=config)

    @staticmethod
    def _get(obj: Any, key: str, default=None):
        if isinstance(obj, dict):
            return obj.get(key, default)
        return getattr(obj, key, default)

    @staticmethod
    def _number(value):
        try:
            result = float(value)
            return result if math.isfinite(result) else None
        except (TypeError, ValueError):
            return None

    def _risk_setting(self, name, default=None):
        risk = self._get(self.config, "risk", {})
        return self._get(risk, name, default)

    def _get_style_config(self, style: str) -> dict:
        styles = self._get(self.config, "trading_styles", {})
        selected = self._get(styles, style)

        if selected is None:
            raise ValueError(
                f"Unsupported trading style: {style}. "
                "Use swing, intraday or positional."
            )

        if isinstance(selected, dict):
            return selected

        return vars(selected)

    def _base_idea(self, symbol, trading_style):
        forecast = self.context.get("ml_forecast") or {}

        return {
            "symbol": symbol,
            "trading_style": trading_style,
            "recommendation": "no_trade",
            "direction": "neutral",
            "position_type": "none",
            "entry_price": None,
            "entry_zone": None,
            "entry_conditions": [],
            "stop_loss": None,
            "stop_loss_method": None,
            "target_1": None,
            "target_2": None,
            "target_3": None,
            "exit_conditions": [],
            "trade_invalidation": [],
            "risk_per_share": None,
            "reward_per_share": None,
            "risk_reward_ratio": None,
            "quantity": None,
            "position_value": None,
            "max_loss": None,
            "reasoning": [],
            "warnings": [],
            "data_quality": self.context.get("data_quality"),
            "data_freshness": self.context.get("data_freshness"),
            "liquidity": self.context.get("liquidity") or {},
            "indicators": self.context.get("indicators") or {},
            "strategies": self.context.get("strategies") or {},
            "ml_forecast_available": forecast.get("available", False),
            "ml_forecasts": forecast.get("forecasts", {}),
            "risk_limit_valid": False,
            "risk_validation": None,
        }

    def generate_trade_idea(
        self,
        symbol: str,
        trading_style: str = "swing",
    ) -> dict:
        """Generate a long trade proposal and apply the independent risk gate."""

        idea = self._base_idea(symbol, trading_style)

        # 1. Validate trading style.
        try:
            style_cfg = self._get_style_config(trading_style)
        except (ValueError, TypeError) as exc:
            idea["warnings"].append(str(exc))
            return idea

        # 2. Validate market context.
        if self.context.get("data_quality") != "valid":
            idea["warnings"].append("Market data is not validated.")
            return idea

        if self.context.get("data_freshness") not in ("current", "recent"):
            idea["warnings"].append("Market data is stale or unavailable.")
            return idea

        if self.context.get("errors"):
            idea["warnings"].append(
                "Market context contains errors; review before trading."
            )
            return idea

        ohlcv = self.context.get("ohlcv") or {}
        indicators = self.context.get("indicators") or {}
        strategies = self.context.get("strategies") or {}
        forecast = self.context.get("ml_forecast") or {}

        close = self._number(ohlcv.get("close"))

        if close is None or close <= 0:
            idea["warnings"].append("Valid closing price is unavailable.")
            return idea

        # 3. Read strategy signal.
        combined = strategies.get("Combined") or {}
        combined_signal = self._number(
            combined.get("latest_signal")
        )

        if combined_signal != 1:
            idea["warnings"].append(
                "No confirmed bullish combined strategy signal. "
                "No long trade will be proposed."
            )

            if combined_signal == -1:
                idea["direction"] = "bearish"
                idea["warnings"].append(
                    "Bearish signals are informational only; "
                    "short trading is not implemented."
                )

            return idea

        idea["direction"] = "bullish"
        idea["position_type"] = "long"

        # 4. Technical indicator evidence.
        rsi_data = indicators.get("rsi_14") or {}
        atr_data = indicators.get("atr_14") or {}

        rsi = self._number(
            rsi_data.get("current")
            if isinstance(rsi_data, dict)
            else rsi_data
        )

        atr = self._number(
            atr_data.get("current")
            if isinstance(atr_data, dict)
            else atr_data
        )

        idea["reasoning"].append(
            "Combined quantitative strategy signal is bullish."
        )

        if rsi is not None:
            idea["reasoning"].append(f"RSI(14): {rsi:.2f}")

            if rsi < 30:
                idea["reasoning"].append(
                    "RSI indicates an oversold condition."
                )
            elif rsi > 70:
                idea["warnings"].append(
                    "RSI is overbought; entry requires extra caution."
                )

        # 5. ML forecasts are supporting evidence only.
        if forecast.get("available"):
            idea["reasoning"].append(
                "Experimental multi-horizon ML forecasts are available "
                "as supporting information only."
            )

            for horizon, result in forecast.get("forecasts", {}).items():
                if not result.get("available"):
                    continue

                predicted_return = self._number(
                    result.get("predicted_return_pct")
                )

                if predicted_return is not None:
                    idea["reasoning"].append(
                        f"ML {horizon} forecast: "
                        f"{predicted_return:+.2f}% "
                        "(experimental, not a trade trigger)."
                    )

        # 6. Calculate stop-loss.
        atr_multiplier = self._number(
            style_cfg.get("atr_multiplier")
        )

        if atr_multiplier is None or atr_multiplier <= 0:
            atr_multiplier = 2.0

        stop = None
        stop_method = None

        if atr is not None and atr > 0:
            try:
                stop = StopLossCalculator.atr_based_stop_loss(
                    close,
                    atr,
                    atr_multiplier,
                )
                stop_method = "ATR-based"
            except (ValueError, TypeError):
                stop = None

        if stop is None:
            stop_pct = self._number(
                self._risk_setting("default_stop_percentage", 0.05)
            )

            if stop_pct is not None and stop_pct > 1:
                stop_pct /= 100.0

            if stop_pct is not None and 0 < stop_pct < 1:
                try:
                    stop = StopLossCalculator.fixed_percentage_stop_loss(
                        close,
                        stop_pct,
                    )
                    stop_method = f"Fixed {stop_pct:.1%}"
                except (ValueError, TypeError):
                    stop = None

        stop = self._number(stop)

        if stop is None or stop <= 0 or stop >= close:
            idea["warnings"].append(
                "A valid long-position stop loss could not be calculated."
            )
            return idea

        # 7. Calculate targets.
        risk_per_share = close - stop

        target_ratio = self._number(
            self._risk_setting("default_target_ratio", 2.0)
        )

        if target_ratio is None or target_ratio <= 0:
            idea["warnings"].append("Invalid target reward/risk setting.")
            return idea

        try:
            target_1 = RiskRewardCalculator.target_price(
                close,
                stop,
                target_ratio,
            )
        except (ValueError, TypeError):
            idea["warnings"].append("Target calculation failed.")
            return idea

        reward_per_share = target_1 - close
        reward_to_risk = reward_per_share / risk_per_share

        target_2 = close + (risk_per_share * target_ratio * 2)
        target_3 = close + (risk_per_share * target_ratio * 3)

        idea.update({
            "entry_price": round(close, 2),
            "entry_zone": {
                "low": round(close * 0.995, 2),
                "high": round(close * 1.005, 2),
            },
            "entry_conditions": [
                "Bullish strategy signal must remain valid.",
                "Wait for confirmation candle close.",
                "Enter only if price remains within the planned entry zone.",
            ],
            "stop_loss": round(stop, 2),
            "stop_loss_method": stop_method,
            "target_1": round(target_1, 2),
            "target_2": round(target_2, 2),
            "target_3": round(target_3, 2),
            "risk_per_share": round(risk_per_share, 2),
            "reward_per_share": round(reward_per_share, 2),
            "risk_reward_ratio": round(reward_to_risk, 2),
            "expected_holding_period": (
                f"{style_cfg.get('holding_period_days', 5)} days"
            ),
        })

        # 8. Capital is mandatory.
        capital = self._number(
            self._risk_setting("initial_capital", None)
        )

        if capital is None or capital <= 0:
            idea["warnings"].append(
                "Trading capital is not configured. "
                "This proposal cannot be approved."
            )
            return idea

        # 9. Normalize risk percentage.
        risk_pct = self._number(
            self._risk_setting("risk_percentage", 0.02)
        )

        if risk_pct is None or risk_pct <= 0:
            idea["warnings"].append("Invalid risk percentage.")
            return idea

        if risk_pct > 1:
            risk_pct /= 100.0

        max_allocation = self._number(
            self._risk_setting("max_allocation_per_stock", 0.10)
        )

        if max_allocation is None or max_allocation <= 0:
            idea["warnings"].append("Invalid stock allocation limit.")
            return idea

        if max_allocation > 1:
            max_allocation /= 100.0

        max_position_value = capital * max_allocation

        # 10. Calculate position size.
        try:
            sizer = PositionSizer(
                equity=capital,
                risk_percentage=risk_pct,
                max_position_value=max_position_value,
            )

            quantity = sizer.calculate_quantity(close, stop)

        except (ValueError, TypeError) as exc:
            idea["warnings"].append(
                f"Position sizing failed: {exc}"
            )
            return idea

        if quantity is None or quantity <= 0:
            idea["warnings"].append(
                "Calculated position quantity is zero. "
                "No trade can be approved."
            )
            return idea

        position_value = close * quantity
        max_loss = risk_per_share * quantity

        idea["quantity"] = int(quantity)
        idea["position_value"] = round(position_value, 2)
        idea["max_loss"] = round(max_loss, 2)

        # 11. Exit and invalidation rules.
        idea["exit_conditions"] = [
            f"Take profit at target 1: {target_1:.2f}.",
            f"Exit if price reaches stop loss: {stop:.2f}.",
            "Review trailing stop after target 1.",
        ]

        idea["trade_invalidation"] = [
            f"Price closes below stop loss at {stop:.2f}.",
            "Combined bullish strategy signal becomes invalid.",
            "Market data becomes stale or invalid.",
        ]

        # 12. Independent risk validation.
        risk_trade = {
            "symbol": symbol,
            "direction": "bullish",
            "position_type": "long",
            "entry_price": close,
            "stop_loss": stop,
            "target_1": target_1,
            "quantity": int(quantity),
        }

        risk_result = self.risk_controller.validate_trade(
            trade=risk_trade,
            context=self.context,
            capital=capital,
        )

        idea["risk_validation"] = risk_result
        idea["risk_limit_valid"] = risk_result["approved"]

        if not risk_result["approved"]:
            idea["recommendation"] = "no_trade"
            idea["warnings"].extend(
                risk_result.get("violations", [])
            )
            idea["warnings"].append(
                "Independent risk controller rejected this proposal."
            )
            return idea

        idea["recommendation"] = "enter"
        idea["reasoning"].append(
            "Independent risk controller approved the proposal."
        )

        return idea
