"""Capital allocation utilities for multi-stock portfolios."""

import math
from typing import Any

import pandas as pd


class CapitalAllocator:
    """Capital allocator for multi-stock portfolios.

    Accepts proposed capital allocations for multiple stocks and applies
    per-stock and portfolio-level constraints. Allocations are scaled down
    proportionally if they exceed the maximum total exposure, but unused
    capital is not automatically redistributed.

    Attributes:
        total_capital: Total portfolio capital in currency units.
        max_allocation_per_stock: Maximum fraction of total capital that
            can be allocated to any single stock.
        max_total_exposure: Maximum fraction of total capital that can be
            deployed across all stocks.
    """

    def __init__(
        self,
        total_capital: float,
        max_allocation_per_stock: float = 0.20,
        max_total_exposure: float = 1.0,
    ) -> None:
        """Initialize the capital allocator.

        Args:
            total_capital: Total portfolio capital in currency units. Must
                be finite and positive.
            max_allocation_per_stock: Maximum fraction of total capital
                allocatable to a single stock (e.g., 0.20 for 20%). Must
                be finite and between 0 and 1 exclusive.
            max_total_exposure: Maximum fraction of total capital that can
                be deployed across all stocks (e.g., 1.0 for 100%). Must
                be finite and between 0 and 1 inclusive.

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

        if not isinstance(max_allocation_per_stock, (int, float)) or isinstance(
            max_allocation_per_stock, bool
        ):
            raise TypeError("max_allocation_per_stock must be a numeric value.")
        if not math.isfinite(max_allocation_per_stock):
            raise ValueError("max_allocation_per_stock must be a finite numeric value.")
        if max_allocation_per_stock <= 0 or max_allocation_per_stock >= 1:
            raise ValueError(
                "max_allocation_per_stock must be between 0 and 1 exclusive."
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
        self.max_allocation_per_stock = float(max_allocation_per_stock)
        self.max_total_exposure = float(max_total_exposure)

    def allocate(
        self,
        proposed_allocations: dict[str, float] | pd.Series | list[tuple[str, float]],
    ) -> dict[str, dict[str, float]]:
        """Allocate capital across multiple stocks with constraints.

        Args:
            proposed_allocations: Either a dictionary mapping stock symbols
                to proposed capital amounts, a pandas Series with symbols as
                index and amounts as values, or a list of (symbol, amount)
                tuples. Negative or invalid amounts are rejected.

        Returns:
            A dictionary mapping each stock symbol to a result dictionary
            with keys:
                - "proposed": Proposed allocation amount.
                - "allocated": Final allocated amount after constraints.
                - "fraction_of_capital": Allocated amount as a fraction of
                  total capital.
                - "rejected": Boolean indicating if the allocation was
                  fully rejected (zero allocated).
                - "reason": Reason for rejection or adjustment, or an empty
                  string if accepted as-is.

        Raises:
            TypeError: If proposed_allocations is not a dict, Series, or
                list of tuples.
            ValueError: If duplicate stock symbols are found in list-based
                input.
        """
        if isinstance(proposed_allocations, pd.Series):
            items = list(proposed_allocations.items())
        elif isinstance(proposed_allocations, dict):
            items = list(proposed_allocations.items())
        elif isinstance(proposed_allocations, list):
            items = proposed_allocations
        else:
            raise TypeError(
                "proposed_allocations must be a dict, pandas Series, or "
                "list of (symbol, amount) tuples."
            )

        # Validate and normalize inputs.
        normalized: dict[str, float] = {}
        seen_symbols: set[str] = set()
        for symbol, amount in items:
            if not isinstance(symbol, str):
                raise TypeError("Stock symbol must be a string.")
            if symbol in seen_symbols:
                raise ValueError(
                    f"Duplicate stock symbol '{symbol}' found in proposed "
                    "allocations."
                )
            seen_symbols.add(symbol)
            if not isinstance(amount, (int, float)) or isinstance(amount, bool):
                raise TypeError(
                    f"Allocation amount for '{symbol}' must be a numeric value."
                )
            if not math.isfinite(amount):
                raise ValueError(
                    f"Allocation amount for '{symbol}' must be a finite numeric value."
                )
            if amount < 0:
                raise ValueError(
                    f"Allocation amount for '{symbol}' must be non-negative."
                )
            if amount == 0:
                continue  # Skip zero allocations.
            normalized[symbol] = float(amount)

        # Compute per-stock caps.
        max_per_stock_value = self.total_capital * self.max_allocation_per_stock
        max_total_value = self.total_capital * self.max_total_exposure

        # Apply per-stock caps.
        capped: dict[str, float] = {}
        for symbol, amount in normalized.items():
            capped[symbol] = min(amount, max_per_stock_value)

        # Check total exposure against max total exposure.
        total_requested = sum(capped.values())
        scale_factor = 1.0
        if total_requested > max_total_value:
            scale_factor = max_total_value / total_requested

        # Apply scaling and build results.
        results: dict[str, dict[str, Any]] = {}
        total_allocated = 0.0

        for symbol in normalized:
            proposed = normalized[symbol]
            after_cap = capped[symbol]
            # Conservative rounding down to two decimal places so allocated
            # amounts never exceed caps due to rounding.
            allocated = math.floor(after_cap * scale_factor * 100.0) / 100.0

            rejected = allocated == 0.0
            if proposed != after_cap:
                reason = f"Capped to per-stock limit of {max_per_stock_value:.2f}."
            elif scale_factor < 1.0:
                reason = (
                    f"Scaled down by factor {scale_factor:.4f} due to "
                    "total exposure limit."
                )
            elif rejected:
                reason = "Allocation rejected (resulted in zero after constraints)."
            else:
                reason = ""

            results[symbol] = {
                "proposed": proposed,
                "allocated": allocated,
                "fraction_of_capital": allocated / self.total_capital,
                "rejected": rejected,
                "reason": reason,
            }
            total_allocated += allocated

        # Add portfolio-level summary.
        results["_portfolio_summary"] = {
            "total_capital": self.total_capital,
            "total_proposed": sum(normalized.values()),
            "total_allocated": round(total_allocated, 2),
            "total_fraction_of_capital": total_allocated / self.total_capital,
            "unused_capital": round(self.total_capital - total_allocated, 2),
            "max_allocation_per_stock": self.max_allocation_per_stock,
            "max_total_exposure": self.max_total_exposure,
        }

        return results

    def __repr__(self) -> str:
        return (
            f"CapitalAllocator(total_capital={self.total_capital}, "
            f"max_allocation_per_stock={self.max_allocation_per_stock}, "
            f"max_total_exposure={self.max_total_exposure})"
        )
