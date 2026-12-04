"""Portfolio-level risk calculations for long-only positions."""

import math
from typing import Any


class PortfolioRisk:
    """Portfolio-level risk metrics for long-only positions.

    Calculates total exposure, exposure percentage, cash remaining,
    number of open positions, individual position weights, and
    concentration checks.

    Accepts positions as a list of dictionaries or a pandas DataFrame
    containing symbol, quantity, and current price columns.

    Attributes:
        total_capital: Total portfolio capital in currency units.
        max_position_weight: Maximum allowed weight for any single position
            (fraction of total capital). Defaults to 0.20 (20%).
        max_total_exposure: Maximum allowed total exposure as a fraction
            of total capital. Defaults to 1.0 (100%).
    """

    def __init__(
        self,
        total_capital: float,
        max_position_weight: float = 0.20,
        max_total_exposure: float = 1.0,
    ) -> None:
        """Initialize the portfolio risk calculator.

        Args:
            total_capital: Total portfolio capital in currency units. Must
                be finite and positive.
            max_position_weight: Maximum weight for any single position
                as a fraction of total capital. Must be finite and between
                0 and 1 exclusive.
            max_total_exposure: Maximum total exposure as a fraction of
                total capital. Must be finite and between 0 and 1
                inclusive.

        Raises:
            TypeError: If any numeric argument is not a real number.
            ValueError: If any argument is out of valid range.
        """
        if not isinstance(total_capital, (int, float)) or isinstance(
            total_capital, bool
        ):
            raise TypeError("total_capital must be a numeric value.")
        if not math.isfinite(total_capital):
            raise ValueError("total_capital must be a finite numeric value.")
        if total_capital <= 0:
            raise ValueError("total_capital must be positive.")

        if not isinstance(max_position_weight, (int, float)) or isinstance(
            max_position_weight, bool
        ):
            raise TypeError("max_position_weight must be a numeric value.")
        if not math.isfinite(max_position_weight):
            raise ValueError("max_position_weight must be a finite numeric value.")
        if max_position_weight <= 0 or max_position_weight >= 1:
            raise ValueError(
                "max_position_weight must be between 0 and 1 exclusive."
            )

        if not isinstance(max_total_exposure, (int, float)) or isinstance(
            max_total_exposure, bool
        ):
            raise TypeError("max_total_exposure must be a numeric value.")
        if not math.isfinite(max_total_exposure):
            raise ValueError("max_total_exposure must be a finite numeric value.")
        if max_total_exposure <= 0 or max_total_exposure > 1:
            raise ValueError("max_total_exposure must be between 0 and 1 inclusive.")

        self.total_capital = float(total_capital)
        self.max_position_weight = float(max_position_weight)
        self.max_total_exposure = float(max_total_exposure)

    @staticmethod
    def _validate_positions_input(positions: Any) -> list[dict[str, Any]]:
        """Validate and normalize positions input.

        Accepts a list of dicts or a pandas DataFrame with columns
        'symbol', 'quantity', and 'price'.

        Args:
            positions: Positions input.

        Returns:
            A list of dictionaries with keys 'symbol', 'quantity', 'price'.

        Raises:
            TypeError: If positions is not a list or DataFrame.
            ValueError: If required columns are missing or values invalid.
        """
        import pandas as pd

        if isinstance(positions, pd.DataFrame):
            required = {"symbol", "quantity", "price"}
            missing = required - set(positions.columns)
            if missing:
                raise ValueError(
                    f"DataFrame missing required columns: {missing}"
                )
            records = positions.to_dict("records")
        elif isinstance(positions, list):
            records = positions
        else:
            raise TypeError(
                "positions must be a list of dicts or a pandas DataFrame "
                "with 'symbol', 'quantity', and 'price' columns."
            )

        normalized: list[dict[str, Any]] = []
        seen_symbols: set[str] = set()
        for i, record in enumerate(records):
            if not isinstance(record, dict):
                raise TypeError(
                    f"Position at index {i} must be a dictionary."
                )
            if "symbol" not in record:
                raise ValueError(
                    f"Position at index {i} missing 'symbol' key."
                )
            if "quantity" not in record:
                raise ValueError(
                    f"Position at index {i} missing 'quantity' key."
                )
            if "price" not in record:
                raise ValueError(
                    f"Position at index {i} missing 'price' key."
                )

            symbol = record["symbol"]
            quantity = record["quantity"]
            price = record["price"]

            if not isinstance(symbol, str):
                raise TypeError(
                    f"Position at index {i}: 'symbol' must be a string."
                )
            if symbol in seen_symbols:
                raise ValueError(
                    f"Duplicate stock symbol '{symbol}' found at index {i}."
                )
            seen_symbols.add(symbol)
            if not isinstance(quantity, (int, float)) or isinstance(
                quantity, bool
            ):
                raise TypeError(
                    f"Position at index {i}: 'quantity' must be numeric."
                )
            if not math.isfinite(quantity):
                raise ValueError(
                    f"Position at index {i}: 'quantity' must be finite."
                )
            if quantity < 0:
                raise ValueError(
                    f"Position at index {i}: 'quantity' must be non-negative."
                )
            if not isinstance(price, (int, float)) or isinstance(price, bool):
                raise TypeError(
                    f"Position at index {i}: 'price' must be numeric."
                )
            if not math.isfinite(price):
                raise ValueError(
                    f"Position at index {i}: 'price' must be finite."
                )
            if price <= 0:
                raise ValueError(
                    f"Position at index {i}: 'price' must be positive."
                )

            normalized.append(
                {
                    "symbol": symbol,
                    "quantity": float(quantity),
                    "price": float(price),
                    "value": float(quantity) * float(price),
                }
            )

        return normalized

    def calculate_position_metrics(
        self,
        positions: list[dict[str, Any]],
    ) -> dict[str, dict[str, Any]]:
        """Calculate per-position risk metrics.

        Args:
            positions: List of position dictionaries with keys 'symbol',
                'quantity', 'price', and optionally 'value'. Can also be a
                pandas DataFrame with the same columns.

        Returns:
            A dictionary mapping symbol to a metrics dictionary with keys:
                - "quantity": Number of shares.
                - "price": Current price per share.
                - "value": Position value (quantity × price).
                - "weight": Position weight as a fraction of total capital.
                - "exceeds_max_weight": Boolean indicating if the position
                  weight exceeds max_position_weight.
        """
        normalized_positions = self._validate_positions_input(positions)
        results: dict[str, dict[str, Any]] = {}

        for position in normalized_positions:
            symbol = position["symbol"]
            quantity = position["quantity"]
            price = position["price"]
            value = position.get("value", quantity * price)

            weight = value / self.total_capital

            results[symbol] = {
                "quantity": quantity,
                "price": price,
                "value": round(value, 2),
                "weight": round(weight, 6),
                "exceeds_max_weight": weight > self.max_position_weight,
            }

        return results

    def calculate_portfolio_metrics(
        self,
        positions: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Calculate portfolio-level risk metrics.

        Args:
            positions: List of position dictionaries with keys 'symbol',
                'quantity', 'price', and optionally 'value'.

        Returns:
            A dictionary with keys:
                - "total_exposure": Sum of all position values.
                - "exposure_percentage": Total exposure as a fraction of
                  total capital.
                - "cash_remaining": Total capital minus total exposure.
                - "number_of_positions": Count of positions with quantity > 0.
                - "max_position_weight": Maximum single position weight.
                - "max_exposure_limit": Configured max total exposure.
                - "exceeds_max_exposure": Boolean indicating if total
                  exposure exceeds max_total_exposure.
                - "concentration_warnings": List of symbols exceeding
                  max_position_weight.
        """
        position_metrics = self.calculate_position_metrics(positions)

        total_exposure = sum(
            m["value"] for m in position_metrics.values()
        )
        exposure_percentage = total_exposure / self.total_capital
        cash_remaining = self.total_capital - total_exposure
        number_of_positions = sum(
            1 for m in position_metrics.values() if m["quantity"] > 0
        )
        max_position_weight = (
            max(m["weight"] for m in position_metrics.values())
            if position_metrics
            else 0.0
        )
        exceeds_max_exposure = exposure_percentage > self.max_total_exposure
        concentration_warnings = [
            symbol
            for symbol, m in position_metrics.items()
            if m["exceeds_max_weight"]
        ]

        return {
            "total_exposure": round(total_exposure, 2),
            "exposure_percentage": round(exposure_percentage, 6),
            "cash_remaining": round(cash_remaining, 2),
            "number_of_positions": number_of_positions,
            "max_position_weight": round(max_position_weight, 6),
            "max_exposure_limit": self.max_total_exposure,
            "exceeds_max_exposure": exceeds_max_exposure,
            "concentration_warnings": concentration_warnings,
        }

    def validate_exposure(
        self,
        positions: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Validate portfolio exposure against configured limits.

        Args:
            positions: List of position dictionaries with keys 'symbol',
                'quantity', 'price', and optionally 'value'.

        Returns:
            A dictionary with keys:
                - "valid": Boolean indicating if all limits are satisfied.
                - "violations": List of violation descriptions.
                - "total_exposure": Current total exposure.
                - "max_total_exposure": Configured maximum total exposure.
                - "max_position_weight": Configured max position weight.
                - "concentration_violations": List of symbols exceeding
                  max position weight.
        """
        portfolio_metrics = self.calculate_portfolio_metrics(positions)
        position_metrics = self.calculate_position_metrics(positions)

        violations: list[str] = []
        concentration_violations: list[str] = []

        if portfolio_metrics["exceeds_max_exposure"]:
            violations.append(
                f"Total exposure ({portfolio_metrics['exposure_percentage']:.2%}) "
                f"exceeds maximum allowed ({self.max_total_exposure:.2%})."
            )

        for symbol, metrics in position_metrics.items():
            if metrics["exceeds_max_weight"]:
                concentration_violations.append(symbol)
                violations.append(
                    f"Position '{symbol}' weight ({metrics['weight']:.2%}) "
                    f"exceeds maximum ({self.max_position_weight:.2%})."
                )

        return {
            "valid": len(violations) == 0,
            "violations": violations,
            "total_exposure": portfolio_metrics["total_exposure"],
            "max_total_exposure": self.max_total_exposure,
            "max_position_weight": self.max_position_weight,
            "concentration_violations": concentration_violations,
        }

    def __repr__(self) -> str:
        return (
            f"PortfolioRisk(total_capital={self.total_capital}, "
            f"max_position_weight={self.max_position_weight}, "
            f"max_total_exposure={self.max_total_exposure})"
        )
