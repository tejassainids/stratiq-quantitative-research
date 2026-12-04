"""Risk/reward ratio utilities for long-position trade evaluation."""

import math


class RiskRewardCalculator:
    """Risk/reward calculator for long positions.

    Computes risk per share, reward per share, risk/reward ratio, and
    target price for a given entry price, stop-loss price, and desired
    reward-to-risk ratio.

    For long positions:
    - Risk per share = Entry price − Stop-loss price
    - Reward per share = Target price − Entry price
    - Risk/reward ratio = Risk per share / Reward per share
    - Target price = Entry price + (Reward-to-risk ratio × Risk per share)

    Validation ensures stop-loss is below entry and target price is above
    entry.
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
    def risk_per_share(
        entry_price: float,
        stop_loss_price: float,
    ) -> float:
        """Calculate the risk per share for a long position.

        Args:
            entry_price: Entry price per share. Must be finite and positive.
            stop_loss_price: Stop-loss price per share. Must be finite,
                positive, and strictly less than entry_price.

        Returns:
            Risk per share in currency units (entry_price − stop_loss_price).

        Raises:
            TypeError: If either price is not a real number.
            ValueError: If prices are invalid or stop-loss is not below
                entry price.
        """
        entry_price = RiskRewardCalculator._validate_price(
            entry_price, "entry_price"
        )
        stop_loss_price = RiskRewardCalculator._validate_price(
            stop_loss_price, "stop_loss_price"
        )

        if stop_loss_price >= entry_price:
            raise ValueError(
                "stop_loss_price must be strictly less than entry_price "
                "for a long position."
            )

        return entry_price - stop_loss_price

    @staticmethod
    def reward_per_share(
        entry_price: float,
        target_price: float,
    ) -> float:
        """Calculate the reward per share for a long position.

        Args:
            entry_price: Entry price per share. Must be finite and positive.
            target_price: Target price per share. Must be finite,
                positive, and strictly greater than entry_price.

        Returns:
            Reward per share in currency units (target_price − entry_price).

        Raises:
            TypeError: If either price is not a real number.
            ValueError: If prices are invalid or target is not above entry.
        """
        entry_price = RiskRewardCalculator._validate_price(
            entry_price, "entry_price"
        )
        target_price = RiskRewardCalculator._validate_price(
            target_price, "target_price"
        )

        if target_price <= entry_price:
            raise ValueError(
                "target_price must be strictly greater than entry_price "
                "for a long position."
            )

        return target_price - entry_price

    @staticmethod
    def risk_reward_ratio(
        entry_price: float,
        stop_loss_price: float,
        target_price: float,
    ) -> float:
        """Calculate the risk/reward ratio for a long position.

        Args:
            entry_price: Entry price per share. Must be finite and positive.
            stop_loss_price: Stop-loss price per share. Must be finite,
                positive, and strictly less than entry_price.
            target_price: Target price per share. Must be finite,
                positive, and strictly greater than entry_price.

        Returns:
            Risk/reward ratio as a decimal (risk_per_share /
            reward_per_share). A value below 1.0 indicates reward exceeds
            risk.

        Raises:
            TypeError: If any price is not a real number.
            ValueError: If prices are invalid or constraints are violated.
        """
        entry_price = RiskRewardCalculator._validate_price(
            entry_price, "entry_price"
        )
        stop_loss_price = RiskRewardCalculator._validate_price(
            stop_loss_price, "stop_loss_price"
        )
        target_price = RiskRewardCalculator._validate_price(
            target_price, "target_price"
        )

        if stop_loss_price >= entry_price:
            raise ValueError(
                "stop_loss_price must be strictly less than entry_price "
                "for a long position."
            )
        if target_price <= entry_price:
            raise ValueError(
                "target_price must be strictly greater than entry_price "
                "for a long position."
            )

        risk_per_share = entry_price - stop_loss_price
        reward_per_share = target_price - entry_price

        return risk_per_share / reward_per_share

    @staticmethod
    def target_price(
        entry_price: float,
        stop_loss_price: float,
        reward_to_risk_ratio: float,
    ) -> float:
        """Calculate the target price for a long position given a desired
        reward-to-risk ratio.

        Args:
            entry_price: Entry price per share. Must be finite and positive.
            stop_loss_price: Stop-loss price per share. Must be finite,
                positive, and strictly less than entry_price.
            reward_to_risk_ratio: Desired reward-to-risk ratio (e.g., 2.0
                means reward is twice the risk). Must be finite and positive.

        Returns:
            Target price per share (entry_price +
            reward_to_risk_ratio × risk_per_share).

        Raises:
            TypeError: If any argument is not a real number.
            ValueError: If arguments are out of valid range.
        """
        entry_price = RiskRewardCalculator._validate_price(
            entry_price, "entry_price"
        )
        stop_loss_price = RiskRewardCalculator._validate_price(
            stop_loss_price, "stop_loss_price"
        )

        if stop_loss_price >= entry_price:
            raise ValueError(
                "stop_loss_price must be strictly less than entry_price "
                "for a long position."
            )

        if not isinstance(reward_to_risk_ratio, (int, float)) or isinstance(
            reward_to_risk_ratio, bool
        ):
            raise TypeError("reward_to_risk_ratio must be a numeric value.")
        if not math.isfinite(reward_to_risk_ratio):
            raise ValueError("reward_to_risk_ratio must be a finite numeric value.")
        if reward_to_risk_ratio <= 0:
            raise ValueError("reward_to_risk_ratio must be positive.")

        risk_per_share = entry_price - stop_loss_price
        target = entry_price + (reward_to_risk_ratio * risk_per_share)

        return target
