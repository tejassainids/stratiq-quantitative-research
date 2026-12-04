"""Stop-loss calculation utilities for long-position risk management."""

import math


class StopLossCalculator:
    """Stop-loss calculator for long positions.

    Provides fixed percentage stop-loss, ATR-based stop-loss, and trailing
    stop-loss calculations. All stop-loss prices for long positions remain
    below the entry price.

    Attributes:
        None (stateless utility class).
    """

    @staticmethod
    def _validate_price(value: float, name: str) -> float:
        """Validate that a value is a finite, positive price.

        Args:
            value: Price value to validate.
            name: Parameter name for error messages.

        Returns:
            The value as a float.

        Raises:
            TypeError: If value is not a real number.
            ValueError: If value is not finite or not positive.
        """
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            raise TypeError(f"{name} must be a numeric value.")
        if not math.isfinite(value):
            raise ValueError(f"{name} must be a finite numeric value.")
        if value <= 0:
            raise ValueError(f"{name} must be positive.")
        return float(value)

    @staticmethod
    def fixed_percentage_stop_loss(
        entry_price: float,
        stop_percentage: float,
    ) -> float:
        """Calculate a fixed percentage stop-loss for a long position.

        Args:
            entry_price: Entry price per share. Must be finite and positive.
            stop_percentage: Stop-loss distance as a decimal below entry
                (e.g., 0.05 for 5%). Must be finite and between 0 and 1
                exclusive.

        Returns:
            Stop-loss price per share (below entry price).

        Raises:
            TypeError: If either argument is not a real number.
            ValueError: If arguments are out of valid range.
        """
        entry_price = StopLossCalculator._validate_price(
            entry_price, "entry_price"
        )

        if not isinstance(stop_percentage, (int, float)) or isinstance(
            stop_percentage, bool
        ):
            raise TypeError("stop_percentage must be a numeric value.")
        if not math.isfinite(stop_percentage):
            raise ValueError("stop_percentage must be a finite numeric value.")
        if stop_percentage <= 0 or stop_percentage >= 1:
            raise ValueError("stop_percentage must be between 0 and 1 exclusive.")

        stop_price = entry_price * (1.0 - stop_percentage)
        return stop_price

    @staticmethod
    def atr_based_stop_loss(
        entry_price: float,
        atr_value: float,
        atr_multiplier: float,
    ) -> float:
        """Calculate an ATR-based stop-loss for a long position.

        The stop-loss is placed at entry price minus the ATR value
        multiplied by the specified multiplier.

        Args:
            entry_price: Entry price per share. Must be finite and positive.
            atr_value: Average True Range value. Must be finite and positive.
            atr_multiplier: Multiplier applied to ATR. Must be finite and
                positive.

        Returns:
            Stop-loss price per share (below entry price).

        Raises:
            TypeError: If any argument is not a real number.
            ValueError: If arguments are out of valid range or if the
                resulting stop-loss is not below entry price.
        """
        entry_price = StopLossCalculator._validate_price(
            entry_price, "entry_price"
        )

        if not isinstance(atr_value, (int, float)) or isinstance(atr_value, bool):
            raise TypeError("atr_value must be a numeric value.")
        if not math.isfinite(atr_value):
            raise ValueError("atr_value must be a finite numeric value.")
        if atr_value <= 0:
            raise ValueError("atr_value must be positive.")

        if not isinstance(atr_multiplier, (int, float)) or isinstance(
            atr_multiplier, bool
        ):
            raise TypeError("atr_multiplier must be a numeric value.")
        if not math.isfinite(atr_multiplier):
            raise ValueError("atr_multiplier must be a finite numeric value.")
        if atr_multiplier <= 0:
            raise ValueError("atr_multiplier must be positive.")

        stop_price = entry_price - (atr_value * atr_multiplier)
        if stop_price >= entry_price:
            raise ValueError(
                "ATR-based stop-loss resulted in a price not below entry "
                "price. Check ATR value and multiplier."
            )
        if stop_price <= 0:
            raise ValueError(
                "ATR-based stop-loss resulted in a non-positive price. "
                "Reduce ATR multiplier."
            )

        return stop_price

    @staticmethod
    def trailing_stop_loss(
        entry_price: float,
        current_price: float,
        stop_percentage: float,
        previous_stop: float | None = None,
    ) -> float:
        """Calculate a trailing stop-loss for a long position.

        A trailing stop-loss moves up as the price rises but never moves
        down. The stop price is the maximum of:
        - The previous stop price (if provided), and
        - current_price × (1 - stop_percentage).

        The stop may move above the original entry price to lock in
        profits. It is never lowered below the previous stop.

        Args:
            entry_price: Entry price per share. Must be finite and positive.
            current_price: Current market price per share. Must be finite
                and positive.
            stop_percentage: Trailing distance as a decimal below the
                current price (e.g., 0.05 for 5%). Must be finite and
                between 0 and 1 exclusive.
            previous_stop: Previous stop-loss price. If provided, must be
                finite and positive. Defaults to None.

        Returns:
            Trailing stop-loss price per share.

        Raises:
            TypeError: If any argument is not a real number.
            ValueError: If arguments are out of valid range.
        """
        entry_price = StopLossCalculator._validate_price(
            entry_price, "entry_price"
        )
        current_price = StopLossCalculator._validate_price(
            current_price, "current_price"
        )

        if not isinstance(stop_percentage, (int, float)) or isinstance(
            stop_percentage, bool
        ):
            raise TypeError("stop_percentage must be a numeric value.")
        if not math.isfinite(stop_percentage):
            raise ValueError("stop_percentage must be a finite numeric value.")
        if stop_percentage <= 0 or stop_percentage >= 1:
            raise ValueError("stop_percentage must be between 0 and 1 exclusive.")

        if previous_stop is not None:
            previous_stop = StopLossCalculator._validate_price(
                previous_stop, "previous_stop"
            )

        # New candidate stop based on current price, kept below the current
        # market price.
        candidate_stop = current_price * (1.0 - stop_percentage)

        # Trailing: take the higher of previous stop and new candidate.
        # This ensures the stop never moves downward.
        if previous_stop is not None:
            stop_price = max(previous_stop, candidate_stop)
        else:
            stop_price = candidate_stop

        return stop_price
