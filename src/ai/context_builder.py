
"""Build structured market context for the AI Quant Trading Copilot."""

from datetime import datetime, timezone
from typing import Any

import numpy as np
import pandas as pd

from src.data.cleaner import clean_ohlcv
from src.data.validator import validate_ohlcv

from src.indicators.atr import calculate_atr
from src.indicators.ema import calculate_ema
from src.indicators.macd import calculate_macd
from src.indicators.rsi import calculate_rsi
from src.indicators.sma import calculate_sma

from src.ml.forecast_predictor import ForecastPredictor

from src.risk.position_sizing import PositionSizer
from src.risk.risk_reward import RiskRewardCalculator
from src.risk.stop_loss import StopLossCalculator

from src.strategies.moving_average import MovingAverageCrossoverStrategy
from src.strategies.rsi_strategy import RSIStrategy
from src.strategies.signal_generator import SignalGenerator
from src.strategies.trend_following import TrendFollowingStrategy


class ContextBuilder:
    """Collect market data, indicators, strategies, forecasts and risk data."""

    STYLE_DEFAULTS = {
        "swing": {
            "fast_sma": 10,
            "slow_sma": 30,
            "rsi_period": 14,
            "oversold": 30.0,
            "overbought": 70.0,
            "atr_period": 14,
            "atr_multiplier": 2.0,
            "holding_period_days": 5,
        },
        "intraday": {
            "fast_sma": 5,
            "slow_sma": 15,
            "rsi_period": 14,
            "oversold": 30.0,
            "overbought": 70.0,
            "atr_period": 14,
            "atr_multiplier": 1.5,
            "holding_period_days": 1,
        },
        "positional": {
            "fast_sma": 20,
            "slow_sma": 50,
            "rsi_period": 14,
            "oversold": 30.0,
            "overbought": 70.0,
            "atr_period": 14,
            "atr_multiplier": 2.5,
            "holding_period_days": 20,
        },
    }

    def __init__(self, data_provider: Any, config: Any) -> None:
        self.data_provider = data_provider
        self.config = config

    @staticmethod
    def _latest_finite(series: pd.Series) -> float | None:
        if series is None or len(series) == 0:
            return None

        value = series.iloc[-1]

        if pd.isna(value) or not np.isfinite(float(value)):
            return None

        return float(value)

    def get_style_parameters(self, trading_style: str) -> dict:
        """Return validated parameters for the selected trading style."""

        if trading_style not in self.STYLE_DEFAULTS:
            raise ValueError(
                f"Unsupported trading style: {trading_style}"
            )

        params = self.STYLE_DEFAULTS[trading_style].copy()

        styles = getattr(self.config, "trading_styles", {})
        style_config = (
            styles.get(trading_style, {})
            if isinstance(styles, dict)
            else getattr(styles, trading_style, {})
        )

        def read_value(names, default):
            for name in names:
                if isinstance(style_config, dict):
                    value = style_config.get(name)
                else:
                    value = getattr(style_config, name, None)

                if value is not None:
                    return value

            return default

        params["fast_sma"] = int(
            read_value(
                ("fast_sma", "fast_window"),
                params["fast_sma"],
            )
        )

        params["slow_sma"] = int(
            read_value(
                ("slow_sma", "slow_window"),
                params["slow_sma"],
            )
        )

        params["rsi_period"] = int(
            read_value(
                ("rsi_period", "rsi_window"),
                params["rsi_period"],
            )
        )

        params["oversold"] = float(
            read_value(
                ("oversold", "rsi_oversold"),
                params["oversold"],
            )
        )

        params["overbought"] = float(
            read_value(
                ("overbought", "rsi_overbought"),
                params["overbought"],
            )
        )

        params["atr_period"] = int(
            read_value(
                ("atr_period",),
                params["atr_period"],
            )
        )

        params["atr_multiplier"] = float(
            read_value(
                ("atr_multiplier",),
                params["atr_multiplier"],
            )
        )

        params["holding_period_days"] = int(
            read_value(
                ("holding_period_days",),
                params["holding_period_days"],
            )
        )

        if (
            params["fast_sma"] <= 0
            or params["slow_sma"] <= params["fast_sma"]
            or params["rsi_period"] <= 0
            or params["atr_period"] <= 0
            or params["atr_multiplier"] <= 0
            or params["holding_period_days"] <= 0
            or not 0 <= params["oversold"] < params["overbought"] <= 100
        ):
            raise ValueError(
                f"Invalid strategy parameters for {trading_style}."
            )

        return params

    def fetch_and_clean(self, symbol: str) -> pd.DataFrame | None:
        """Fetch and clean historical OHLCV data."""

        try:
            raw = self.data_provider.get_historical_data(symbol)

            if raw is None or raw.empty:
                return None

            cleaned = clean_ohlcv(raw)

            if cleaned is None or cleaned.empty:
                return None

            return cleaned

        except Exception:
            return None

    def validate_data(self, data: pd.DataFrame) -> dict:
        return validate_ohlcv(data)

    def compute_indicators(
        self,
        data: pd.DataFrame,
        trading_style: str = "swing",
    ) -> dict:
        """Calculate technical indicators using style parameters."""

        params = self.get_style_parameters(trading_style)
        close = data["Close"]
        result: dict[str, Any] = {}

        windows = sorted(
            set(
                (
                    10,
                    20,
                    50,
                    params["fast_sma"],
                    params["slow_sma"],
                )
            )
        )

        for window in windows:
            values = calculate_sma(close, window)

            result[f"sma_{window}"] = {
                "current": self._latest_finite(values),
                "nan_count": int(values.isna().sum()),
            }

        for window in (10, 20):
            values = calculate_ema(close, window)

            result[f"ema_{window}"] = {
                "current": self._latest_finite(values),
                "nan_count": int(values.isna().sum()),
            }

        rsi = calculate_rsi(
            close,
            window=params["rsi_period"],
        )

        result[f"rsi_{params['rsi_period']}"] = {
            "current": self._latest_finite(rsi),
            "nan_count": int(rsi.isna().sum()),
        }

        macd_df = calculate_macd(
            close,
            fast=12,
            slow=26,
            signal=9,
        )

        result["macd"] = {
            "macd": self._latest_finite(macd_df["MACD"]),
            "signal": self._latest_finite(macd_df["Signal"]),
            "histogram": self._latest_finite(macd_df["Histogram"]),
            "nan_count": int(macd_df["MACD"].isna().sum()),
        }

        atr = calculate_atr(
            data,
            window=params["atr_period"],
        )

        result[f"atr_{params['atr_period']}"] = {
            "current": self._latest_finite(atr),
            "nan_count": int(atr.isna().sum()),
        }

        return result

    def compute_strategy_signals(
        self,
        data: pd.DataFrame,
        trading_style: str = "swing",
    ) -> dict:
        """Generate individual and combined style-specific signals."""

        params = self.get_style_parameters(trading_style)

        strategies = {
            "MovingAverageCrossoverStrategy": MovingAverageCrossoverStrategy(
                fast_window=params["fast_sma"],
                slow_window=params["slow_sma"],
                ma_type="sma",
            ),
            "RSIStrategy": RSIStrategy(
                rsi_window=params["rsi_period"],
                oversold=params["oversold"],
                overbought=params["overbought"],
            ),
            "TrendFollowingStrategy": TrendFollowingStrategy(
                fast_window=params["fast_sma"],
                slow_window=params["slow_sma"],
            ),
        }

        results: dict[str, Any] = {}

        for name, strategy in strategies.items():
            try:
                signals = strategy.generate_signals(data)

                results[name] = {
                    "latest_signal": self._latest_finite(signals),
                    "buy_count": int((signals == 1).sum()),
                    "sell_count": int((signals == -1).sum()),
                    "hold_count": int((signals == 0).sum()),
                    "nan_count": int(signals.isna().sum()),
                }

            except Exception as exc:
                results[name] = {
                    "latest_signal": None,
                    "buy_count": 0,
                    "sell_count": 0,
                    "hold_count": 0,
                    "nan_count": 0,
                    "error": str(exc),
                }

        try:
            signal_generator = SignalGenerator(
                list(strategies.values())
            )

            combined_df = signal_generator.generate_signals(data)
            combined = combined_df["Combined"]

            results["Combined"] = {
                "latest_signal": self._latest_finite(combined),
                "buy_count": int((combined == 1).sum()),
                "sell_count": int((combined == -1).sum()),
                "hold_count": int((combined == 0).sum()),
                "nan_count": int(combined.isna().sum()),
            }

        except Exception as exc:
            results["Combined"] = {
                "latest_signal": None,
                "buy_count": 0,
                "sell_count": 0,
                "hold_count": 0,
                "nan_count": 0,
                "error": str(exc),
            }

        return results

    def compute_liquidity_metrics(self, data: pd.DataFrame) -> dict:
        """Calculate volume and traded-value liquidity metrics."""

        recent = data.tail(20)

        if recent.empty:
            return {
                "available": False,
                "relative_volume": None,
                "latest_volume": None,
                "average_volume_20": None,
                "average_turnover_20": None,
            }

        latest_volume = float(recent["Volume"].iloc[-1])
        average_volume = float(recent["Volume"].mean())

        turnover = recent["Close"] * recent["Volume"]
        average_turnover = float(turnover.mean())

        relative_volume = (
            latest_volume / average_volume
            if average_volume > 0
            else None
        )

        values = [
            latest_volume,
            average_volume,
            average_turnover,
        ]

        available = all(
            np.isfinite(value) for value in values
        )

        return {
            "available": available,
            "latest_volume": latest_volume,
            "average_volume_20": average_volume,
            "relative_volume": (
                float(relative_volume)
                if relative_volume is not None
                and np.isfinite(relative_volume)
                else None
            ),
            "average_turnover_20": average_turnover,
        }

    def compute_risk_metrics(
        self,
        data: pd.DataFrame,
        entry_price: float | None = None,
        stop_loss_price: float | None = None,
        capital: float | None = None,
        trading_style: str = "swing",
    ) -> dict:
        """Calculate preliminary long-position risk metrics."""

        params = self.get_style_parameters(trading_style)
        result: dict[str, Any] = {}

        current_price = self._latest_finite(data["Close"])

        if current_price is None or current_price <= 0:
            return {
                "available": False,
                "note": "Latest closing price is unavailable or invalid.",
            }

        result["current_price"] = current_price

        try:
            result["stop_loss_fixed_5pct"] = (
                StopLossCalculator.fixed_percentage_stop_loss(
                    current_price,
                    0.05,
                )
            )
        except (ValueError, TypeError):
            result["stop_loss_fixed_5pct"] = None

        try:
            atr = calculate_atr(
                data,
                window=params["atr_period"],
            )
            atr_current = self._latest_finite(atr)

            if atr_current is not None and atr_current > 0:
                result["stop_loss_atr"] = (
                    StopLossCalculator.atr_based_stop_loss(
                        current_price,
                        atr_current,
                        params["atr_multiplier"],
                    )
                )
            else:
                result["stop_loss_atr"] = None

        except Exception:
            result["stop_loss_atr"] = None

        if capital is None or entry_price is None:
            result["position_sizing"] = None
            result["risk_reward"] = None
            return result

        try:
            capital = float(capital)
            entry_price = float(entry_price)

            if (
                not np.isfinite(capital)
                or not np.isfinite(entry_price)
                or capital <= 0
                or entry_price <= 0
            ):
                raise ValueError(
                    "Capital and entry price must be positive."
                )

            if stop_loss_price is None:
                stop_loss_price = result["stop_loss_fixed_5pct"]

            if stop_loss_price is None:
                raise ValueError(
                    "A valid stop-loss price is required."
                )

            stop_loss_price = float(stop_loss_price)

            if (
                not np.isfinite(stop_loss_price)
                or stop_loss_price <= 0
                or stop_loss_price >= entry_price
            ):
                raise ValueError(
                    "Invalid long-position stop-loss price."
                )

            risk_config = getattr(self.config, "risk", None)
            risk_percentage = getattr(
                risk_config,
                "risk_percentage",
                0.02,
            )

            if risk_percentage > 1:
                risk_percentage /= 100.0

            sizer = PositionSizer(
                equity=capital,
                risk_percentage=risk_percentage,
            )

            quantity = sizer.calculate_quantity(
                entry_price,
                stop_loss_price,
            )

            target = RiskRewardCalculator.target_price(
                entry_price,
                stop_loss_price,
                2.0,
            )

            risk_per_share = entry_price - stop_loss_price
            reward_per_share = target - entry_price

            result["position_sizing"] = {
                "risk_amount": sizer.risk_amount(),
                "quantity": quantity,
                "position_value": sizer.position_value(
                    entry_price,
                    quantity,
                ),
                "risk_per_share": risk_per_share,
            }

            result["risk_reward"] = {
                "target_price": target,
                "risk_per_share": risk_per_share,
                "reward_per_share": reward_per_share,
                "risk_reward_ratio": (
                    risk_per_share / reward_per_share
                    if reward_per_share > 0
                    else None
                ),
                "reward_to_risk_ratio": (
                    reward_per_share / risk_per_share
                    if risk_per_share > 0
                    else None
                ),
            }

        except (ValueError, TypeError, ZeroDivisionError):
            result["position_sizing"] = None
            result["risk_reward"] = None

        return result

    def compute_ml_forecast(self, data: pd.DataFrame) -> dict:
        """Generate actual multi-horizon regression forecasts."""

        try:
            predictor = ForecastPredictor(
                horizons=(1, 5, 10, 20),
            )

            return predictor.predict(data)

        except Exception as exc:
            return {
                "available": False,
                "probability_up": None,
                "uncertainty": None,
                "forecasts": {},
                "note": f"Regression forecasting unavailable: {exc}",
            }

    @staticmethod
    def _calculate_freshness(timestamp: Any) -> tuple[str, int]:
        """Calculate calendar-day age of the latest market observation."""

        last_date = pd.Timestamp(timestamp)

        if last_date.tzinfo is None:
            now = pd.Timestamp.now().tz_localize(None)
        else:
            now = pd.Timestamp.now(tz=last_date.tz)

        days_old = max(
            0,
            (now.normalize() - last_date.normalize()).days,
        )

        if days_old <= 1:
            status = "current"
        elif days_old <= 5:
            status = "recent"
        else:
            status = "stale"

        return status, days_old

    def build_full_context(
        self,
        symbol: str,
        capital: float | None = None,
        entry_price: float | None = None,
        stop_loss_price: float | None = None,
        trading_style: str = "swing",
    ) -> dict:
        """Build the complete structured market-analysis context."""

        context: dict[str, Any] = {
            "symbol": symbol,
            "analysis_timestamp": datetime.now(timezone.utc).isoformat(),
            "trading_style": trading_style,
            "strategy_configuration": None,
            "data_freshness": "unknown",
            "data_quality": "unknown",
            "ohlcv": None,
            "indicators": None,
            "strategies": None,
            "liquidity": None,
            "risk": None,
            "ml_forecast": None,
            "errors": [],
            "warnings": [],
        }

        try:
            params = self.get_style_parameters(trading_style)
            context["strategy_configuration"] = params
        except Exception as exc:
            context["errors"].append(str(exc))
            context["data_quality"] = "invalid"
            return context

        data = self.fetch_and_clean(symbol)

        if data is None:
            context["data_freshness"] = "unavailable"
            context["data_quality"] = "unavailable"
            context["errors"].append(
                f"Could not fetch or clean historical data for {symbol}."
            )
            return context

        try:
            validation = self.validate_data(data)

            context["data_quality"] = (
                "valid"
                if validation.get("is_valid", False)
                else "invalid"
            )

            context["validation"] = validation
            context["errors"].extend(validation.get("errors", []))
            context["warnings"].extend(validation.get("warnings", []))

        except Exception as exc:
            context["data_quality"] = "invalid"
            context["errors"].append(
                f"Market data validation failed: {exc}"
            )
            return context

        latest = data.iloc[-1]

        context["ohlcv"] = {
            "open": float(latest["Open"]),
            "high": float(latest["High"]),
            "low": float(latest["Low"]),
            "close": float(latest["Close"]),
            "volume": float(latest["Volume"]),
            "date": str(latest.name),
        }

        try:
            freshness, days_old = self._calculate_freshness(latest.name)

            context["data_freshness"] = freshness
            context["data_freshness_days"] = days_old

        except Exception as exc:
            context["data_freshness"] = "unknown"
            context["errors"].append(
                f"Could not determine data freshness: {exc}"
            )

        try:
            context["indicators"] = self.compute_indicators(
                data,
                trading_style,
            )
        except Exception as exc:
            context["errors"].append(
                f"Indicator computation failed: {exc}"
            )

        try:
            context["strategies"] = self.compute_strategy_signals(
                data,
                trading_style,
            )
        except Exception as exc:
            context["errors"].append(
                f"Strategy computation failed: {exc}"
            )

        try:
            context["liquidity"] = self.compute_liquidity_metrics(data)
        except Exception as exc:
            context["liquidity"] = {
                "available": False,
                "relative_volume": None,
                "note": str(exc),
            }

        try:
            context["risk"] = self.compute_risk_metrics(
                data,
                entry_price=entry_price,
                stop_loss_price=stop_loss_price,
                capital=capital,
                trading_style=trading_style,
            )
        except Exception as exc:
            context["errors"].append(
                f"Risk computation failed: {exc}"
            )

        if (
            context["data_quality"] == "valid"
            and context["data_freshness"] in ("current", "recent")
        ):
            context["ml_forecast"] = self.compute_ml_forecast(data)
        else:
            context["ml_forecast"] = {
                "available": False,
                "probability_up": None,
                "uncertainty": None,
                "forecasts": {},
                "note": (
                    "Forecast withheld because market data is invalid, "
                    "stale, or its freshness could not be established."
                ),
            }

        return context

