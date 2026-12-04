"""Performance metrics for the backtesting engine."""

import math

import numpy as np
import pandas as pd

TRADING_DAYS_PER_YEAR = 252


def _validate_numeric_finite(value: float, name: str) -> float:
    """Validate that a value is a finite numeric type.

    Args:
        value: Value to validate.
        name: Name of the parameter (for error messages).

    Returns:
        The value as a float.

    Raises:
        TypeError: If value is not numeric.
        ValueError: If value is not finite.
    """
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        raise TypeError(f"{name} must be a numeric value.")
    if not math.isfinite(value):
        raise ValueError(f"{name} must be a finite numeric value.")
    return float(value)


def _validate_series(series: pd.Series, name: str) -> pd.Series:
    """Validate that a value is a pandas Series.

    Args:
        series: Value to validate.
        name: Name of the parameter (for error messages).

    Returns:
        The series itself.

    Raises:
        TypeError: If series is not a pandas Series.
    """
    if not isinstance(series, pd.Series):
        raise TypeError(f"{name} must be a pandas Series.")
    return series


def total_return(equity_curve: pd.Series) -> float:
    """Calculate total return from an equity curve.

    Args:
        equity_curve: Series of portfolio values over time.

    Returns:
        Total return as a decimal (e.g., 0.25 for 25%).
        Returns 0.0 if the curve has fewer than 2 points or contains
        invalid (non-finite or non-positive) values.
    """
    _validate_series(equity_curve, "equity_curve")
    if len(equity_curve) < 2:
        return 0.0
    if equity_curve.isna().any():
        return 0.0
    if not np.all(np.isfinite(equity_curve.values)):
        return 0.0
    if (equity_curve <= 0).any():
        return 0.0
    start = equity_curve.iloc[0]
    end = equity_curve.iloc[-1]
    return (end / start) - 1.0


def annualized_return(equity_curve: pd.Series) -> float:
    """Calculate compound annual growth rate (CAGR) from an equity curve.

    Assumes equally-spaced daily observations and 252 trading days per year.

    Args:
        equity_curve: Series of portfolio values over time.

    Returns:
        CAGR as a decimal (e.g., 0.15 for 15%).
        Returns 0.0 if insufficient data, non-positive values, or invalid
        equity values.
    """
    _validate_series(equity_curve, "equity_curve")
    if len(equity_curve) < 2:
        return 0.0
    if equity_curve.isna().any():
        return 0.0
    if not np.all(np.isfinite(equity_curve.values)):
        return 0.0
    if (equity_curve <= 0).any():
        return 0.0
    start = equity_curve.iloc[0]
    end = equity_curve.iloc[-1]

    n_days = len(equity_curve) - 1
    if n_days <= 0:
        return 0.0

    years = n_days / TRADING_DAYS_PER_YEAR
    if years <= 0:
        return 0.0

    return (end / start) ** (1.0 / years) - 1.0


def annualized_volatility(daily_returns: pd.Series) -> float:
    """Calculate annualized volatility from daily returns.

    Assumes equally-spaced daily observations and 252 trading days per year.

    Args:
        daily_returns: Series of daily percentage returns (decimals).

    Returns:
        Annualized volatility as a decimal.
        Returns 0.0 if insufficient data or invalid values.
    """
    _validate_series(daily_returns, "daily_returns")
    clean = daily_returns.dropna()
    clean = clean[np.isfinite(clean)]
    if len(clean) < 2:
        return 0.0
    return float(clean.std() * math.sqrt(TRADING_DAYS_PER_YEAR))


def sharpe_ratio(daily_returns: pd.Series, risk_free_rate: float = 0.0) -> float:
    """Calculate the annualized Sharpe ratio.

    Assumes equally-spaced daily observations and 252 trading days per year.
    Risk-free rate is expressed as an annual decimal (default 0.0).

    Args:
        daily_returns: Series of daily percentage returns (decimals).
        risk_free_rate: Annual risk-free rate as a decimal. Defaults to 0.0.
            Must be a finite numeric value.

    Returns:
        Annualized Sharpe ratio.
        Returns 0.0 if volatility is zero or insufficient data.

    Raises:
        TypeError: If risk_free_rate is not numeric.
        ValueError: If risk_free_rate is not finite.
    """
    _validate_series(daily_returns, "daily_returns")
    _validate_numeric_finite(risk_free_rate, "risk_free_rate")
    clean = daily_returns.dropna()
    clean = clean[np.isfinite(clean)]
    if len(clean) < 2:
        return 0.0

    mean_daily = clean.mean()
    std_daily = clean.std()

    if std_daily == 0 or pd.isna(std_daily):
        return 0.0

    daily_rf = risk_free_rate / TRADING_DAYS_PER_YEAR
    excess_daily = mean_daily - daily_rf
    return float(excess_daily * math.sqrt(TRADING_DAYS_PER_YEAR) / std_daily)


def max_drawdown(equity_curve: pd.Series) -> float:
    """Calculate the maximum drawdown from an equity curve.

    Maximum drawdown is the largest peak-to-trough decline.

    Args:
        equity_curve: Series of portfolio values over time.

    Returns:
        Maximum drawdown as a positive decimal (e.g., 0.20 for 20% drawdown).
        Returns 0.0 if insufficient data or invalid values.
    """
    _validate_series(equity_curve, "equity_curve")
    if len(equity_curve) < 2:
        return 0.0

    clean = equity_curve.dropna()
    clean = clean[np.isfinite(clean) & (clean > 0)]
    if len(clean) < 2:
        return 0.0

    running_max = clean.cummax()
    drawdown = (clean - running_max) / running_max
    max_dd = drawdown.min()
    if pd.isna(max_dd):
        return 0.0
    return float(abs(max_dd))


def win_rate(trade_returns: pd.Series) -> float:
    """Calculate the win rate from a series of trade returns.

    Args:
        trade_returns: Series of per-trade net returns (decimals).

    Returns:
        Win rate as a decimal between 0 and 1.
        Returns 0.0 if there are no trades.
    """
    _validate_series(trade_returns, "trade_returns")
    clean = trade_returns.dropna()
    clean = clean[np.isfinite(clean)]
    if len(clean) == 0:
        return 0.0
    winning = (clean > 0).sum()
    return float(winning / len(clean))


def profit_factor(trade_returns: pd.Series) -> float:
    """Calculate the profit factor from a series of trade returns.

    Profit factor = gross profit / gross loss.

    Args:
        trade_returns: Series of per-trade net returns (decimals).

    Returns:
        Profit factor. Returns 0.0 if no trades.
        Returns float('inf') if there are gains but no losses.
    """
    _validate_series(trade_returns, "trade_returns")
    clean = trade_returns.dropna()
    clean = clean[np.isfinite(clean)]
    if len(clean) == 0:
        return 0.0

    gross_profit = clean[clean > 0].sum()
    gross_loss = clean[clean < 0].sum()

    if gross_loss == 0:
        if gross_profit > 0:
            return float("inf")
        return 0.0
    return float(abs(gross_profit / gross_loss))


def number_of_trades(trade_returns: pd.Series) -> int:
    """Count the number of completed trades.

    Args:
        trade_returns: Series of per-trade net returns (decimals).

    Returns:
        Number of completed trades.
    """
    _validate_series(trade_returns, "trade_returns")
    clean = trade_returns.dropna()
    clean = clean[np.isfinite(clean)]
    return int(len(clean))


def average_trade_return(trade_returns: pd.Series) -> float:
    """Calculate the average return per trade.

    Args:
        trade_returns: Series of per-trade net returns (decimals).

    Returns:
        Average trade return as a decimal. Returns 0.0 if no trades.
    """
    _validate_series(trade_returns, "trade_returns")
    clean = trade_returns.dropna()
    clean = clean[np.isfinite(clean)]
    if len(clean) == 0:
        return 0.0
    return float(clean.mean())


def calculate_all_metrics(
    equity_curve: pd.Series,
    daily_returns: pd.Series,
    trade_returns: pd.Series,
    risk_free_rate: float = 0.0,
) -> dict:
    """Calculate all performance metrics at once.

    Args:
        equity_curve: Series of portfolio values over time.
        daily_returns: Series of daily percentage returns (decimals).
        trade_returns: Series of per-trade net returns (decimals).
        risk_free_rate: Annual risk-free rate as a decimal. Defaults to 0.0.
            Must be a finite numeric value.

    Returns:
        Dictionary containing all calculated metrics.

    Raises:
        TypeError: If risk_free_rate is not numeric.
        ValueError: If risk_free_rate is not finite.
    """
    _validate_numeric_finite(risk_free_rate, "risk_free_rate")
    return {
        "total_return": total_return(equity_curve),
        "annualized_return": annualized_return(equity_curve),
        "annualized_volatility": annualized_volatility(daily_returns),
        "sharpe_ratio": sharpe_ratio(daily_returns, risk_free_rate),
        "max_drawdown": max_drawdown(equity_curve),
        "win_rate": win_rate(trade_returns),
        "profit_factor": profit_factor(trade_returns),
        "number_of_trades": number_of_trades(trade_returns),
        "average_trade_return": average_trade_return(trade_returns),
    }
