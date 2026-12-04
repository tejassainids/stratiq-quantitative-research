"""Signal generator for running multiple strategies and combining outputs."""

import pandas as pd

from src.strategies.base import BaseStrategy


class SignalGenerator:
    """Runs multiple strategies on the same data and combines their signals.

    Each strategy's signal is stored in a separate column of the output
    DataFrame. A combined signal is computed using a simple majority vote:

    - +1 (Buy) if more strategies vote buy than sell.
    - -1 (Sell) if more strategies vote sell than buy.
    - 0 (Hold) if votes are tied.

    Strategies that return NaN for a given date do not cast a vote for that
    date, preventing false signals from missing indicator values.
    """

    def __init__(self, strategies: list[BaseStrategy] | None = None) -> None:
        """Initialize the signal generator.

        Args:
            strategies: Optional list of strategy instances to run.
        """
        validated: list[BaseStrategy] = []
        for strategy in strategies or []:
            if not isinstance(strategy, BaseStrategy):
                raise TypeError("strategy must be an instance of BaseStrategy.")
            validated.append(strategy)
        self.strategies: list[BaseStrategy] = validated

    def add_strategy(self, strategy: BaseStrategy) -> None:
        """Add a strategy to the generator.

        Args:
            strategy: A BaseStrategy instance.
        """
        if not isinstance(strategy, BaseStrategy):
            raise TypeError("strategy must be an instance of BaseStrategy.")
        self.strategies.append(strategy)

    def generate_signals(self, data: pd.DataFrame) -> pd.DataFrame:
        """Generate signals from all registered strategies.

        Args:
            data: OHLCV DataFrame with a date index.

        Returns:
            A DataFrame with one column per strategy (named by strategy class)
            plus a "Combined" column with the majority-vote signal.
        """
        if not isinstance(data, pd.DataFrame):
            raise TypeError("data must be a pandas DataFrame.")
        if len(data) == 0:
            raise ValueError("DataFrame cannot be empty.")
        if not self.strategies:
            raise ValueError("No strategies have been registered.")

        signal_columns: dict[str, pd.Series] = {}
        used_names: set[str] = set()

        for strategy in self.strategies:
            # Build a globally unique, readable column name per strategy
            # instance. Start with the strategy class name and append numeric
            # suffixes until a name not already in use is found.
            base_name = strategy.__class__.__name__
            column_name = base_name
            suffix = 1
            while column_name in used_names:
                column_name = f"{base_name}_{suffix}"
                suffix += 1
            used_names.add(column_name)

            signals = strategy.generate_signals(data)
            if not isinstance(signals, pd.Series):
                raise TypeError(
                    f"{column_name}.generate_signals() must return a pandas Series."
                )
            # Align to the input index and drop any extra indices.
            signals = signals.reindex(data.index)
            signal_columns[column_name] = signals

        signals_df = pd.DataFrame(signal_columns, index=data.index)

        # Compute combined signal via majority vote.
        # Count buy (+1) and sell (-1) votes per row, ignoring NaN.
        buy_votes = (signals_df == 1).sum(axis=1)
        sell_votes = (signals_df == -1).sum(axis=1)

        combined = pd.Series(0, index=data.index, dtype=float)
        combined[buy_votes > sell_votes] = 1
        combined[sell_votes > buy_votes] = -1
        # Ties (buy_votes == sell_votes) remain 0.

        signals_df["Combined"] = combined

        return signals_df
