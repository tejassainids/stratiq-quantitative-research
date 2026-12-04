"""Backtesting engine for trading strategies."""

from typing import Optional, Union

import numpy as np
import pandas as pd

from src.backtesting.costs import TransactionCosts
from src.backtesting.metrics import (
    annualized_return,
    annualized_volatility,
    average_trade_return,
    max_drawdown,
    number_of_trades,
    profit_factor,
    sharpe_ratio,
    total_return,
    win_rate,
)

ALLOWED_SIGNAL_VALUES = {1.0, -1.0, 0.0, 1, -1, 0}


class Backtester:
    """Long-only backtesting engine.

    Simulates a long-only trading strategy using historical OHLCV data and
    strategy-generated signals. Signals are executed at the next day's open
    to avoid look-ahead bias.

    Each trading session generates two return components:
      * Overnight return: previous Close to current Open, earned by the
        position held overnight.
      * Intraday return: current Open to current Close, earned by the
        position held during the session after signal execution.

    Signal interpretation:
        +1 = Enter or maintain a long position.
        -1 = Exit the long position and move to cash.
         0 = Hold the existing position (does NOT close an open position).
        NaN = No new instruction; keep the existing position.

    Execution timing:
        A signal generated at the close of day t is executed at the open of
        day t+1. Existing positions earn overnight returns before an exit at
        the next Open. New positions earn returns only after their entry at
        the current Open.

    Attributes:
        data: OHLCV DataFrame with Open, High, Low, Close, Volume columns.
        initial_capital: Starting portfolio value.
        costs: TransactionCosts instance for commission and slippage.
        benchmark: Optional benchmark price series (e.g., index Close).
    """

    def __init__(
        self,
        data: pd.DataFrame,
        initial_capital: float = 100000.0,
        costs: Optional[TransactionCosts] = None,
        benchmark: Optional[pd.Series] = None,
    ) -> None:
        """Initialize the backtester.

        Args:
            data: OHLCV DataFrame with a date index and at least Open and
                Close columns. Prices must be numeric, finite, and strictly
                positive. Index must be sorted with no duplicates.
            initial_capital: Starting portfolio value in currency units.
                Must be finite, numeric, and positive.
            costs: TransactionCosts instance. Defaults to zero costs.
            benchmark: Optional price series for buy-and-hold comparison.
                Must share the same index as data, contain only finite
                positive values.

        Raises:
            TypeError: If data is not a DataFrame or initial_capital is not
                numeric.
            ValueError: If required columns are missing, prices are invalid,
                index is unsorted/duplicated, initial_capital is not
                positive/finite, or benchmark is invalid.
        """
        if not isinstance(data, pd.DataFrame):
            raise TypeError("data must be a pandas DataFrame.")
        if len(data) == 0:
            raise ValueError("data cannot be empty.")

        required_columns = ("Open", "Close")
        missing = [c for c in required_columns if c not in data.columns]
        if missing:
            raise ValueError(f"Missing required columns: {missing}")

        # Validate prices: numeric, finite, strictly positive.
        for col in required_columns:
            col_data = data[col]
            if not pd.api.types.is_numeric_dtype(col_data):
                raise TypeError(f"Column '{col}' must contain numeric values.")
            if col_data.isna().any():
                raise ValueError(f"Column '{col}' contains missing values.")
            if not np.all(np.isfinite(col_data.values)):
                raise ValueError(f"Column '{col}' contains non-finite values.")
            if (col_data <= 0).any():
                raise ValueError(f"Column '{col}' must contain strictly positive values.")

        # Validate index: sorted, no duplicates.
        if not data.index.is_monotonic_increasing:
            raise ValueError("data index must be sorted in ascending order.")
        if data.index.has_duplicates:
            raise ValueError("data index contains duplicate values.")

        # Validate initial capital.
        if not isinstance(initial_capital, (int, float)) or isinstance(
            initial_capital, bool
        ):
            raise TypeError("initial_capital must be a numeric value.")
        if not np.isfinite(initial_capital):
            raise ValueError("initial_capital must be a finite numeric value.")
        if initial_capital <= 0:
            raise ValueError("initial_capital must be positive.")

        if costs is None:
            costs = TransactionCosts()
        if not isinstance(costs, TransactionCosts):
            raise TypeError("costs must be a TransactionCosts instance.")

        if benchmark is not None:
            if not isinstance(benchmark, pd.Series):
                raise TypeError("benchmark must be a pandas Series.")
            if not benchmark.index.equals(data.index):
                raise ValueError("benchmark index must match data index.")
            if benchmark.isna().any():
                raise ValueError("benchmark contains missing values.")
            if not np.all(np.isfinite(benchmark.values)):
                raise ValueError("benchmark contains non-finite values.")
            if (benchmark <= 0).any():
                raise ValueError("benchmark must contain strictly positive values.")

        self.data = data.copy()
        self.initial_capital = float(initial_capital)
        self.costs = costs
        self.benchmark = benchmark

    def _extract_signals(
        self, signals: Union[pd.Series, pd.DataFrame]
    ) -> pd.Series:
        """Extract a signal Series from a Series or DataFrame.

        If a DataFrame is supplied, it must contain a ``Combined`` column.

        Args:
            signals: Signal Series or DataFrame with a Combined column.

        Returns:
            A pandas Series of signals aligned with self.data's index.

        Raises:
            TypeError: If signals is not a Series or DataFrame.
            ValueError: If a DataFrame lacks a Combined column or signals
                contain invalid values.
        """
        if isinstance(signals, pd.Series):
            signal_series = signals.copy()
        elif isinstance(signals, pd.DataFrame):
            if "Combined" not in signals.columns:
                raise ValueError(
                    "signals DataFrame must contain a 'Combined' column."
                )
            signal_series = signals["Combined"].copy()
        else:
            raise TypeError("signals must be a pandas Series or DataFrame.")

        # Align to the data index (no modification of original).
        signal_series = signal_series.reindex(self.data.index)

        # Validate signal values: must be +1, -1, 0, or NaN.
        valid_values = signal_series.dropna()
        if len(valid_values) > 0:
            unique_vals = set(valid_values.unique())
            if not unique_vals.issubset(ALLOWED_SIGNAL_VALUES):
                invalid = unique_vals - ALLOWED_SIGNAL_VALUES
                raise ValueError(
                    f"signals contain invalid values: {invalid}. "
                    "Allowed values are +1, -1, 0, or NaN."
                )

        return signal_series

    def run(
        self, signals: Union[pd.Series, pd.DataFrame]
    ) -> dict:
        """Run the backtest.

        Args:
            signals: A pandas Series of signals (+1, -1, 0) or a DataFrame
                containing a ``Combined`` column. Signals are indexed by date
                and aligned with self.data.

        Returns:
            A dictionary with the following keys:
                - "portfolio_history": DataFrame with daily equity, position,
                  overnight and intraday returns, costs, and benchmark.
                - "trade_log": DataFrame with completed trade details.
                - "open_position": Dictionary with open trade details or
                  None if no open position at end.
                - "metrics": Dictionary of performance metrics.
                - "benchmark_comparison": Dictionary comparing strategy vs
                  benchmark (empty dict if no benchmark supplied).
        """
        signal_series = self._extract_signals(signals)

        n = len(self.data)
        open_prices = self.data["Open"]
        close_prices = self.data["Close"]
        dates = self.data.index

        # Initialize arrays.
        position = np.zeros(n, dtype=int)  # position held during each day
        equity = np.zeros(n, dtype=float)
        overnight_ret = np.zeros(n, dtype=float)
        intraday_ret = np.zeros(n, dtype=float)
        daily_ret = np.zeros(n, dtype=float)
        cost_applied = np.zeros(n, dtype=bool)

        equity[0] = self.initial_capital
        position[0] = 0  # Start in cash on day 0
        daily_ret[0] = np.nan  # First observation is starting capital, not a return

        cost_rate = self.costs.cost_rate()

        # Walk through days.
        # Signal at close of day t-1 determines position at open of day t.
        for t in range(1, n):
            prev_signal = signal_series.iloc[t - 1]

            # Determine position for day t based on signal at t-1.
            if pd.isna(prev_signal):
                # No new instruction: keep previous position.
                position[t] = position[t - 1]
            elif prev_signal == 1:
                position[t] = 1  # Enter or maintain long.
            elif prev_signal == -1:
                position[t] = 0  # Exit to cash.
            elif prev_signal == 0:
                position[t] = position[t - 1]  # Hold existing position.
            else:
                position[t] = position[t - 1]  # Fallback: hold.

            # Overnight return: position held from close[t-1] to open[t].
            if position[t - 1] == 1:
                overnight_ret[t] = (
                    open_prices.iloc[t] / close_prices.iloc[t - 1] - 1.0
                )
            else:
                overnight_ret[t] = 0.0

            # Intraday return: position held from open[t] to close[t].
            if position[t] == 1:
                intraday_ret[t] = (
                    close_prices.iloc[t] / open_prices.iloc[t] - 1.0
                )
            else:
                intraday_ret[t] = 0.0

            # Apply transaction costs when position changes.
            if position[t] != position[t - 1]:
                cost_applied[t] = True
                cost_factor = 1.0 - cost_rate
            else:
                cost_factor = 1.0

            # Equity evolution: overnight * intraday * costs.
            equity[t] = (
                equity[t - 1]
                * (1.0 + overnight_ret[t])
                * (1.0 + intraday_ret[t])
                * cost_factor
            )

            # Total daily return.
            daily_ret[t] = equity[t] / equity[t - 1] - 1.0

        # Build portfolio history DataFrame.
        portfolio_history = pd.DataFrame(
            {
                "position": position,
                "equity": equity,
                "overnight_return": overnight_ret,
                "intraday_return": intraday_ret,
                "daily_return": daily_ret,
                "cost_applied": cost_applied,
            },
            index=dates,
        )

        # Add benchmark equity curve if available.
        if self.benchmark is not None:
            benchmark_values = self.benchmark.reindex(dates)
            if len(benchmark_values) > 0 and benchmark_values.iloc[0] > 0:
                benchmark_equity = (
                    self.initial_capital
                    * benchmark_values
                    / benchmark_values.iloc[0]
                )
                benchmark_daily_ret = benchmark_values.pct_change()
            else:
                benchmark_equity = pd.Series(np.nan, index=dates, dtype=float)
                benchmark_daily_ret = pd.Series(np.nan, index=dates, dtype=float)
            portfolio_history["benchmark_equity"] = benchmark_equity
            portfolio_history["benchmark_return"] = benchmark_daily_ret

        # Build trade log (completed trades).
        trade_log, open_position = self._build_trade_log_and_open(
            position,
            open_prices,
            close_prices,
            equity,
            overnight_ret,
            dates,
            cost_rate,
        )

        # Calculate performance metrics using net trade returns.
        equity_series = pd.Series(equity, index=dates)
        daily_ret_series = pd.Series(daily_ret, index=dates)

        if len(trade_log) > 0:
            trade_returns = trade_log["net_return_pct"]
        else:
            trade_returns = pd.Series(dtype=float)

        metrics_dict = {
            "total_return": total_return(equity_series),
            "annualized_return": annualized_return(equity_series),
            "annualized_volatility": annualized_volatility(daily_ret_series),
            "sharpe_ratio": sharpe_ratio(daily_ret_series),
            "max_drawdown": max_drawdown(equity_series),
            "win_rate": win_rate(trade_returns),
            "profit_factor": profit_factor(trade_returns),
            "number_of_trades": number_of_trades(trade_returns),
            "average_trade_return": average_trade_return(trade_returns),
            "initial_capital": self.initial_capital,
            "final_equity": float(equity[-1]),
            "open_position_value": (
                float(open_position["market_value"]) if open_position else 0.0
            ),
        }

        # Benchmark comparison.
        benchmark_comparison = {}
        if self.benchmark is not None and "benchmark_equity" in portfolio_history:
            bench_eq = portfolio_history["benchmark_equity"].dropna()
            bench_ret = portfolio_history["benchmark_return"].dropna()
            if len(bench_eq) > 0 and len(bench_ret) > 1:
                benchmark_comparison = {
                    "benchmark_total_return": total_return(bench_eq),
                    "benchmark_annualized_return": annualized_return(bench_eq),
                    "benchmark_annualized_volatility": annualized_volatility(
                        bench_ret
                    ),
                    "benchmark_sharpe_ratio": sharpe_ratio(bench_ret),
                    "benchmark_max_drawdown": max_drawdown(bench_eq),
                    "strategy_vs_benchmark_return": metrics_dict["total_return"]
                    - total_return(bench_eq),
                    "strategy_vs_benchmark_sharpe": metrics_dict["sharpe_ratio"]
                    - sharpe_ratio(bench_ret),
                }

        return {
            "portfolio_history": portfolio_history,
            "trade_log": trade_log,
            "open_position": open_position,
            "metrics": metrics_dict,
            "benchmark_comparison": benchmark_comparison,
        }

    def _build_trade_log_and_open(
        self,
        position: np.ndarray,
        open_prices: pd.Series,
        close_prices: pd.Series,
        equity: np.ndarray,
        overnight_ret: np.ndarray,
        dates,
        cost_rate: float,
    ) -> tuple:
        """Build completed trade log and open position info.

        Execution model:
          - Entry at Open[t_entry], exit at Open[t_exit].
          - Trade-level P&L and net returns are calculated from correctly
            timed equity values that track the portfolio simulation:
            * Entry baseline = portfolio equity immediately before the entry
              transaction cost at Open[t_entry], before any intraday return
              on the entry day. The entry cost is reflected in trade-level
              P&L because exit_equity already deducts the exit cost while
              entry_capital does not deduct the entry cost.
            * Exit equity = equity after overnight return and exit cost at
              Open[t_exit], before any intraday movement (cash intraday).
            * Open positions are marked to market at the final Close using
              the actual equity path.
          - This ensures trade-level P&L and net return are mathematically
            consistent with the portfolio equity curve.

        Args:
            position: Array of positions (0 or 1) per day.
            open_prices: Series of open prices.
            close_prices: Series of close prices.
            equity: Array of equity values per day.
            dates: Index of dates.
            cost_rate: Transaction cost rate as a decimal.
            overnight_ret: Array of overnight returns per day (Close[t-1] to Open[t]).

        Returns:
            Tuple of (trade_log DataFrame, open_position dict or None).
        """
        trades = []
        open_position = None

        in_position = False
        entry_date = None
        entry_price = None
        entry_index = None
        entry_capital = None

        for t in range(len(position)):
            if not in_position and position[t] == 1:
                # Enter long at Open[t].
                # Sequence:
                #   1. Equity at Close[t-1] = equity[t-1] (or initial_capital if t=0).
                #   2. Overnight return from Close[t-1] to Open[t]:
                #      position[t-1] = 0 (cash), so overnight return = 0.
                #      No overnight return is applied to the new position
                #      before its entry.
                #   3. Entry transaction cost at Open[t]:
                #      The entry cost is NOT deducted from entry_capital here.
                #      Instead, it is reflected in trade-level P&L because
                #      exit_equity (which deducts exit cost) minus
                #      entry_capital (which does not deduct entry cost)
                #      captures both costs.
                entry_capital = (
                    equity[t - 1] if t > 0 else self.initial_capital
                )

                in_position = True
                entry_date = dates[t]
                entry_index = t
                entry_price = float(open_prices.iloc[t])
            elif in_position and position[t] == 0:
                # Exit long at Open[t].
                # Sequence:
                #   1. Equity at Close[t-1] = equity[t-1] (position was long).
                #   2. Overnight return from Close[t-1] to Open[t]:
                #      equity_after_overnight = equity[t-1] * (1 + overnight_ret[t]).
                #   3. Exit transaction cost at Open[t]:
                #      exit_equity = equity_after_overnight * (1 - cost_rate).
                #   4. Intraday return on day t = 0 (portfolio in cash).
                #      equity[t] already equals exit_equity because
                #      intraday_ret[t] = 0 when position[t] = 0.
                equity_after_overnight = equity[t - 1] * (
                    1.0 + overnight_ret[t]
                )
                exit_equity = equity_after_overnight * (1.0 - cost_rate)

                exit_date = dates[t]
                exit_price = float(open_prices.iloc[t])

                # Net P&L from actual equity path: includes overnight,
                # intraday, entry costs, and exit costs.
                pnl = exit_equity - entry_capital
                # Net return consistent with P&L and starting capital.
                net_return = pnl / entry_capital if entry_capital != 0 else 0.0
                # Gross return from prices (informational only).
                gross_return = (exit_price / entry_price) - 1.0

                trades.append(
                    {
                        "entry_date": entry_date,
                        "entry_price": entry_price,
                        "exit_date": exit_date,
                        "exit_price": exit_price,
                        "gross_return_pct": gross_return,
                        "net_return_pct": net_return,
                        "pnl": pnl,
                        "bars_held": t - entry_index,
                    }
                )

                in_position = False
                entry_date = None
                entry_price = None
                entry_index = None
                entry_capital = None

        # Handle open position at end of data.
        if in_position:
            last_idx = len(position) - 1
            exit_price = float(close_prices.iloc[last_idx])
            # Mark to market using actual equity at end (includes all
            # overnight and intraday returns earned while holding).
            exit_equity = equity[last_idx]
            gross_return = (exit_price / entry_price) - 1.0
            # Unrealized P&L from actual equity path.
            unrealized_pnl = exit_equity - entry_capital
            # Unrealized net return consistent with P&L and starting capital.
            net_return = (
                unrealized_pnl / entry_capital if entry_capital != 0 else 0.0
            )
            # Market value of the open position equals current equity
            # (fully invested long position).
            market_value = exit_equity

            open_position = {
                "entry_date": entry_date,
                "entry_price": entry_price,
                "current_date": dates[last_idx],
                "current_price": exit_price,
                "gross_return_pct": gross_return,
                "unrealized_net_return_pct": net_return,
                "unrealized_pnl": unrealized_pnl,
                "market_value": market_value,
                "bars_held": last_idx - entry_index,
            }

        if len(trades) == 0:
            trade_log = pd.DataFrame(
                columns=[
                    "entry_date",
                    "entry_price",
                    "exit_date",
                    "exit_price",
                    "gross_return_pct",
                    "net_return_pct",
                    "pnl",
                    "bars_held",
                ]
            )
        else:
            trade_log = pd.DataFrame(trades)

        return trade_log, open_position
