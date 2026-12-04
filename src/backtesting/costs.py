"""Transaction cost model for the backtesting engine."""

import math


class TransactionCosts:
    """Configurable transaction cost model.

    Models commission and slippage costs as basis points (bps) of traded
    value. One basis point equals 0.01% (1 bps = 0.0001).

    Attributes:
        commission_bps: Commission rate in basis points per trade side.
        slippage_bps: Slippage rate in basis points per trade side.
    """

    def __init__(
        self,
        commission_bps: float = 0.0,
        slippage_bps: float = 0.0,
    ) -> None:
        """Initialize the transaction cost model.

        Args:
            commission_bps: Commission rate in basis points (e.g., 5.0 = 0.05%).
                Defaults to 0.0. Must be non-negative and finite.
            slippage_bps: Slippage rate in basis points (e.g., 2.0 = 0.02%).
                Defaults to 0.0. Must be non-negative and finite.

        Raises:
            TypeError: If either argument is not a numeric type.
            ValueError: If either argument is negative or not finite.
        """
        if not isinstance(commission_bps, (int, float)) or isinstance(
            commission_bps, bool
        ):
            raise TypeError("commission_bps must be a numeric value.")
        if not isinstance(slippage_bps, (int, float)) or isinstance(
            slippage_bps, bool
        ):
            raise TypeError("slippage_bps must be a numeric value.")
        if commission_bps < 0:
            raise ValueError("commission_bps must be non-negative.")
        if slippage_bps < 0:
            raise ValueError("slippage_bps must be non-negative.")
        if not math.isfinite(commission_bps):
            raise ValueError("commission_bps must be a finite numeric value.")
        if not math.isfinite(slippage_bps):
            raise ValueError("slippage_bps must be a finite numeric value.")

        self.commission_bps = float(commission_bps)
        self.slippage_bps = float(slippage_bps)

    @property
    def total_cost_bps(self) -> float:
        """Total transaction cost in basis points per trade side."""
        return self.commission_bps + self.slippage_bps

    def cost_rate(self) -> float:
        """Total cost as a decimal fraction (e.g., 0.0007 for 7 bps)."""
        return self.total_cost_bps / 10000.0

    def entry_cost_rate(self) -> float:
        """Cost rate applied when entering a position (buying)."""
        return self.cost_rate()

    def exit_cost_rate(self) -> float:
        """Cost rate applied when exiting a position (selling)."""
        return self.cost_rate()

    def __repr__(self) -> str:
        return (
            f"TransactionCosts(commission_bps={self.commission_bps}, "
            f"slippage_bps={self.slippage_bps})"
        )
