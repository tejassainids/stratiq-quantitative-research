

"""Independent risk controller for AI Quant Trading."""

from typing import Any
import math


class RiskController:
    """Independent validation gate for proposed long trades."""

    def __init__(self, config: Any = None):
        self.config = config
        self.risk_config = getattr(config, "risk", config)

        raw_risk = self._setting("risk_percentage", 0.02)

        # Accept either fractional (0.02) or percentage (2.0) format.
        self.risk_fraction = (
            raw_risk if 0 < raw_risk <= 1 else raw_risk / 100.0
        )

        self.max_position_weight = self._setting(
            "max_position_weight", 0.10
        )
        self.max_total_exposure = self._setting(
            "max_total_exposure", 0.80
        )
        self.max_allocation_per_stock = self._setting(
            "max_allocation_per_stock", 0.10
        )
        self.min_risk_reward_ratio = self._setting(
            "min_risk_reward_ratio", 1.5
        )

    def _setting(self, name: str, default: Any) -> Any:
        if isinstance(self.risk_config, dict):
            return self.risk_config.get(name, default)
        return getattr(self.risk_config, name, default)

    @staticmethod
    def _number(value: Any) -> float | None:
        try:
            number = float(value)
            if math.isfinite(number):
                return number
        except (TypeError, ValueError):
            pass
        return None

    @staticmethod
    def _first(data: dict, *keys: str) -> Any:
        for key in keys:
            value = data.get(key)
            if value is not None:
                return value
        return None

    def validate_trade(
        self,
        trade: dict,
        context: dict | None = None,
        portfolio_positions: list | None = None,
        capital: float | None = None,
    ) -> dict:

        context = context or {}
        portfolio_positions = portfolio_positions or []

        violations = []
        warnings = []
        metrics = {}

        if not isinstance(trade, dict):
            return {
                "approved": False,
                "status": "rejected",
                "decision": "NO TRADE",
                "violations": ["Trade proposal must be a dictionary."],
                "warnings": [],
                "metrics": {},
            }

        # 1. Market data validation
        if context.get("data_quality") not in (None, "valid"):
            violations.append("Market data quality is not valid.")

        if context.get("data_freshness") not in (
            None, "current", "recent"
        ):
            violations.append("Market data is stale or unavailable.")

        if context.get("errors"):
            violations.append("Market context contains data errors.")

        if context.get("warnings"):
            warnings.extend(context["warnings"])

        # 2. Direction validation
        direction = str(
            self._first(trade, "direction", "signal", "side") or ""
        ).lower()

        position_type = str(
            trade.get("position_type", "long")
        ).lower()

        if direction in ("bearish", "sell", "short", "-1"):
            violations.append(
                "Short trades are not supported by the current risk engine."
            )

        if position_type in ("short", "informational_short"):
            violations.append(
                "Short-position calculations are not implemented."
            )

        # 3. Price validation
        entry = self._number(
            self._first(trade, "entry_price", "entry", "current_price")
        )
        stop = self._number(
            self._first(trade, "stop_loss", "stop_loss_price", "stop")
        )
        target = self._number(
            self._first(trade, "target_1", "target_price", "target")
        )

        if entry is None or entry <= 0:
            violations.append("Entry price must be positive and finite.")

        if stop is None or stop <= 0:
            violations.append("Stop-loss must be positive and finite.")

        if target is None or target <= 0:
            violations.append("Target must be positive and finite.")

        if entry is not None and stop is not None and stop >= entry:
            violations.append("Long stop-loss must be below entry.")

        if entry is not None and target is not None and target <= entry:
            violations.append("Long target must be above entry.")

        # 4. Capital validation
        if capital is None:
            capital = self._number(
                self._first(trade, "capital", "available_capital")
            )

        if capital is None:
            capital = self._number(
                self._first(context, "capital", "total_capital")
            )

        if capital is None:
            capital = self._number(
                self._setting("initial_capital", None)
            )

        if capital is None or capital <= 0:
            violations.append("Valid trading capital is required.")

        quantity = self._number(trade.get("quantity"))

        if quantity is None or quantity <= 0:
            violations.append("A positive position quantity is required.")
        elif not quantity.is_integer():
            violations.append("Position quantity must be a whole number.")

        # 5. Position and risk calculations
        position_value = None

        if (
            entry is not None
            and stop is not None
            and quantity is not None
            and quantity > 0
        ):
            position_value = entry * quantity
            risk_amount = (entry - stop) * quantity

            metrics["position_value"] = position_value
            metrics["risk_amount"] = risk_amount

            if capital is not None and capital > 0:
                risk_limit = capital * self.risk_fraction

                metrics["risk_fraction"] = self.risk_fraction
                metrics["maximum_allowed_trade_risk"] = risk_limit

                if risk_amount > risk_limit:
                    violations.append(
                        "Trade risk exceeds the configured per-trade risk limit."
                    )

                position_weight = position_value / capital

                allocation_limit = min(
                    self.max_position_weight,
                    self.max_allocation_per_stock,
                )

                metrics["position_weight"] = position_weight
                metrics["maximum_position_weight"] = allocation_limit

                if position_weight > allocation_limit:
                    violations.append(
                        "Position value exceeds the maximum stock allocation."
                    )

        # 6. Reward-to-risk validation
        if (
            entry is not None
            and stop is not None
            and target is not None
            and stop < entry < target
        ):
            reward = target - entry
            risk = entry - stop
            ratio = reward / risk

            metrics["reward_per_share"] = reward
            metrics["risk_per_share"] = risk
            metrics["reward_to_risk_ratio"] = ratio

            if ratio < self.min_risk_reward_ratio:
                violations.append(
                    "Trade does not meet the minimum reward-to-risk ratio."
                )

        # 7. Portfolio exposure validation
        if capital is not None and capital > 0:
            existing_exposure = 0.0

            for position in portfolio_positions:
                if not isinstance(position, dict):
                    continue

                value = self._number(
                    self._first(position, "position_value", "value")
                )

                if value is None:
                    qty = self._number(position.get("quantity"))
                    price = self._number(position.get("price"))

                    if qty is not None and price is not None:
                        value = qty * price

                if value is not None and value > 0:
                    existing_exposure += value

            proposed_exposure = position_value or 0.0
            total_exposure = existing_exposure + proposed_exposure
            exposure_ratio = total_exposure / capital

            metrics["existing_exposure"] = existing_exposure
            metrics["proposed_total_exposure"] = total_exposure
            metrics["total_exposure_ratio"] = exposure_ratio

            if exposure_ratio > self.max_total_exposure:
                violations.append(
                    "Trade would exceed the maximum total portfolio exposure."
                )

        # 8. Final decision
        approved = len(violations) == 0

        return {
            "approved": approved,
            "status": "approved" if approved else "rejected",
            "decision": "APPROVED" if approved else "NO TRADE",
            "symbol": trade.get("symbol"),
            "violations": violations,
            "warnings": warnings,
            "metrics": metrics,
            "risk_checks_passed": approved,
        }

    def validate(self, *args, **kwargs) -> dict:
        return self.validate_trade(*args, **kwargs)
