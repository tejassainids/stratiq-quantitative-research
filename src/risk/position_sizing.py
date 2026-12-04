"""Position sizing utilities for long-only risk management."""

import math


class PositionSizer:
    """Fixed fractional position sizer for long positions.

    Calculates the number of shares to buy based on a fixed fractional
    risk model. The risk amount is determined as a percentage of account
    equity, and the quantity is derived from the risk per share
    (entry price minus stop-loss price).

    Core formula:

        Risk amount   = Account equity × Risk percentage
        Risk per share = Entry price − Stop-loss price
        Quantity      = Risk amount / Risk per share

    For long positions, the stop-loss price must be below the entry price.

    Attributes:
        equity: Account equity in currency units.
        risk_percentage: Fraction of equity to risk per trade (0 to 1).
        max_position_value: Optional cap on total position value.
        commission_bps: Optional commission in basis points (not applied
            to quantity calculation, stored for reference).
    """

    def __init__(
        self,
        equity: float,
        risk_percentage: float,
        max_position_value: float | None = None,
    ) -> None:
        """Initialize the position sizer.

        Args:
            equity: Total account equity in currency units. Must be finite
                and positive.
            risk_percentage: Fraction of equity to risk per trade as a
                decimal (e.g., 0.02 for 2%). Must be finite and between
                0 and 1 exclusive.
            max_position_value: Optional maximum position value in
                currency units. Must be finite and positive if provided.

        Raises:
            TypeError: If any numeric argument is not a real number.
            ValueError: If any argument is out of valid range.
        """
        if not isinstance(equity, (int, float)) or isinstance(equity, bool):
            raise TypeError("equity must be a numeric value.")
        if not math.isfinite(equity):
            raise ValueError("equity must be a finite numeric value.")
        if equity <= 0:
            raise ValueError("equity must be positive.")

        if not isinstance(risk_percentage, (int, float)) or isinstance(
            risk_percentage, bool
        ):
            raise TypeError("risk_percentage must be a numeric value.")
        if not math.isfinite(risk_percentage):
            raise ValueError("risk_percentage must be a finite numeric value.")
        if risk_percentage <= 0 or risk_percentage >= 1:
            raise ValueError("risk_percentage must be between 0 and 1 exclusive.")

        if max_position_value is not None:
            if not isinstance(max_position_value, (int, float)) or isinstance(
                max_position_value, bool
            ):
                raise TypeError("max_position_value must be a numeric value.")
            if not math.isfinite(max_position_value):
                raise ValueError("max_position_value must be a finite numeric value.")
            if max_position_value <= 0:
                raise ValueError("max_position_value must be positive.")

        self.equity = float(equity)
        self.risk_percentage = float(risk_percentage)
        self.max_position_value = (
            float(max_position_value) if max_position_value is not None else None
        )

    def risk_amount(self) -> float:
        """Calculate the total dollar amount at risk for a single trade.

        Returns:
            Risk amount in currency units (equity × risk_percentage).
        """
        return self.equity * self.risk_percentage

    def calculate_quantity(
        self,
        entry_price: float,
        stop_loss_price: float,
    ) -> int:
        """Calculate the whole-share quantity for a long position.

        Args:
            entry_price: Entry price per share. Must be finite and positive.
            stop_loss_price: Stop-loss price per share. Must be finite,
                positive, and strictly less than entry_price.

        Returns:
            Whole number of shares to purchase (floor division).

        Raises:
            TypeError: If either price is not a real number.
            ValueError: If prices are invalid or stop-loss is not below
                entry price.
        """
        if not isinstance(entry_price, (int, float)) or isinstance(
            entry_price, bool
        ):
            raise TypeError("entry_price must be a numeric value.")
        if not math.isfinite(entry_price):
            raise ValueError("entry_price must be a finite numeric value.")
        if entry_price <= 0:
            raise ValueError("entry_price must be positive.")

        if not isinstance(stop_loss_price, (int, float)) or isinstance(
            stop_loss_price, bool
        ):
            raise TypeError("stop_loss_price must be a numeric value.")
        if not math.isfinite(stop_loss_price):
            raise ValueError("stop_loss_price must be a finite numeric value.")
        if stop_loss_price <= 0:
            raise ValueError("stop_loss_price must be positive.")
        if stop_loss_price >= entry_price:
            raise ValueError(
                "stop_loss_price must be strictly less than entry_price "
                "for a long position."
            )

        risk_amount = self.risk_amount()
        risk_per_share = entry_price - stop_loss_price

        quantity = risk_amount / risk_per_share

        # Floor to whole shares (cannot buy fractional shares).
        quantity_int = int(math.floor(quantity))

        # Apply maximum position value constraint if configured.
        if self.max_position_value is not None:
            max_quantity = int(math.floor(self.max_position_value / entry_price))
            quantity_int = min(quantity_int, max_quantity)

        if quantity_int < 1:
            return 0

        return quantity_int

    def position_value(
        self,
        entry_price: float,
        quantity: int,
    ) -> float:
        """Calculate the total position value for a given quantity.

        Args:
            entry_price: Entry price per share. Must be finite and positive.
            quantity: Number of shares. Must be a non-negative integer.

        Returns:
            Position value in currency units (entry_price × quantity).

        Raises:
            TypeError: If arguments are of incorrect type.
            ValueError: If arguments are out of valid range.
        """
        if not isinstance(entry_price, (int, float)) or isinstance(
            entry_price, bool
        ):
            raise TypeError("entry_price must be a numeric value.")
        if not math.isfinite(entry_price):
            raise ValueError("entry_price must be a finite numeric value.")
        if entry_price <= 0:
            raise ValueError("entry_price must be positive.")

        if not isinstance(quantity, int) or isinstance(quantity, bool):
            raise TypeError("quantity must be an integer.")
        if quantity < 0:
            raise ValueError("quantity must be non-negative.")

        return entry_price * quantity

    def __repr__(self) -> str:
        return (
            f"PositionSizer(equity={self.equity}, "
            f"risk_percentage={self.risk_percentage}, "
            f"max_position_value={self.max_position_value})"
        )
