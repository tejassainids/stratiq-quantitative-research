"""Forecast interpreter for the AI Quant Trading Copilot.

Interprets outputs from the existing ML forecasting modules. Supports
different forecast horizons for intraday, swing and positional trading.
Distinguishes forecasts from guaranteed returns. Does not fabricate
forecast values or probabilities.
"""

from typing import Any


class ForecastInterpreter:
    """Interprets ML forecast outputs for trading decisions.

    Takes ML prediction outputs (direction, probability, model info) and
    translates them into actionable forecast interpretations for different
    trading horizons. Clearly distinguishes forecasts from guaranteed
    returns and reports model uncertainty.

    Attributes:
        context: Market context dictionary containing ML forecast data.
    """

    def __init__(self, context: dict) -> None:
        """Initialize the forecast interpreter.

        Args:
            context: Market context dictionary containing ml_forecast data.
        """
        self.context = context or {}
        self.ml_forecast = self.context.get("ml_forecast") or {}

    def interpret_forecast(
        self,
        horizon: str = "next_session",
    ) -> dict:
        """Interpret ML forecast for a given horizon.

        Args:
            horizon: Forecast horizon string (e.g. "next_session",
                "1_day", "5_days", "20_days").

        Returns:
            Dictionary with forecast interpretation including direction,
            probability, scenarios and uncertainty.
        """
        available = self.ml_forecast.get("available", False)
        prediction = self.ml_forecast.get("prediction")
        prob_up = self.ml_forecast.get("probability_up")
        model = self.ml_forecast.get("model")
        note = self.ml_forecast.get("note")

        result: dict[str, Any] = {
            "horizon": horizon,
            "forecast_available": available,
            "model": model,
            "direction": None,
            "probability_up": prob_up,
            "predicted_return": None,
            "predicted_price": None,
            "bullish_scenario": None,
            "base_scenario": None,
            "bearish_scenario": None,
            "uncertainty": None,
            "interpretation": None,
            "model_validation": None,
        }

        if not available:
            result["interpretation"] = (
                f"No ML forecast available for {horizon} horizon. "
                f"{note or 'Model not trained or data insufficient.'}"
            )
            result["model_validation"] = (
                "No validated model available. Do not trade based on "
                "forecasts."
            )
            return result

        # Interpret direction
        if prediction == 1:
            result["direction"] = "bullish"
        elif prediction == 0:
            result["direction"] = "bearish"
        else:
            result["direction"] = "neutral"

        # Interpret probability
        if prob_up is not None:
            if prob_up > 0.7:
                result["uncertainty"] = "low"
            elif prob_up > 0.6:
                result["uncertainty"] = "moderate"
            elif prob_up > 0.55:
                result["uncertainty"] = "elevated"
            else:
                result["uncertainty"] = "high"

        # Build interpretation text
        direction_text = result["direction"]
        prob_text = f" ({prob_up:.1%})" if prob_up is not None else ""

        result["interpretation"] = (
            f"ML model ({model or 'unknown'}) predicts a "
            f"{direction_text} direction for the {horizon} horizon"
            f"{prob_text}. "
        )

        if prob_up is not None:
            if prob_up > 0.7:
                result["interpretation"] += (
                    "High confidence in directional move."
                )
            elif prob_up > 0.6:
                result["interpretation"] += (
                    "Moderate confidence in directional move."
                )
            elif prob_up > 0.55:
                result["interpretation"] += (
                    "Low confidence - weak directional signal."
                )
            else:
                result["interpretation"] += (
                    "No clear directional signal - avoid trading "
                    "based on forecast alone."
                )

        # Model validation info
        result["model_validation"] = (
            "Model trained on historical data. Past performance does "
            "not guarantee future results. Forecasts are probabilistic, "
            "not deterministic."
        )

        # Scenario construction (based on ATR if available)
        indicators = self.context.get("indicators") or {}
        ohlcv = self.context.get("ohlcv") or {}
        close_price = ohlcv.get("close") if ohlcv else None
        atr_val = None
        if indicators:
            atr14 = indicators.get("atr_14", {})
            atr_val = atr14.get("current") if isinstance(atr14, dict) else None

        if close_price is not None and atr_val is not None and atr_val > 0:
            result["bullish_scenario"] = {
                "price": round(close_price + atr_val, 2),
                "return_pct": round((atr_val / close_price) * 100, 2),
            }
            result["base_scenario"] = {
                "price": round(close_price, 2),
                "return_pct": 0.0,
            }
            result["bearish_scenario"] = {
                "price": round(close_price - atr_val, 2),
                "return_pct": round((-atr_val / close_price) * 100, 2),
            }

        return result

    def interpret_multi_horizon(
        self,
        horizons: list[str] | None = None,
    ) -> dict[str, Any]:
        """Interpret forecasts for multiple horizons.

        Args:
            horizons: List of horizon strings. If None, uses defaults
                based on available data.

        Returns:
            Dictionary mapping horizon names to interpretation results.
        """
        if horizons is None:
            horizons = ["next_session"]

        results: dict[str, Any] = {}
        for h in horizons:
            results[h] = self.interpret_forecast(h)

        return results

    def compare_with_strategy(
        self,
        strategy_signal: int | None,
    ) -> dict:
        """Compare ML forecast with strategy signal.

        Args:
            strategy_signal: Strategy signal (+1, -1, or 0).

        Returns:
            Dictionary with agreement assessment.
        """
        prediction = self.ml_forecast.get("prediction")

        result: dict[str, Any] = {
            "ml_prediction": prediction,
            "strategy_signal": strategy_signal,
            "agreement": None,
            "combined_signal": None,
            "note": None,
        }

        if prediction is None or strategy_signal is None:
            result["note"] = (
                "Insufficient data for comparison - ML forecast or "
                "strategy signal missing."
            )
            return result

        # Map prediction to signal
        pred_signal = 1 if prediction == 1 else (-1 if prediction == 0 else 0)

        if pred_signal == strategy_signal:
            result["agreement"] = "agree"
            result["combined_signal"] = pred_signal
            result["note"] = (
                "ML forecast and strategy signal agree - "
                "increased confidence."
            )
        elif pred_signal != strategy_signal and pred_signal != 0 and strategy_signal != 0:
            result["agreement"] = "disagree"
            result["combined_signal"] = 0
            result["note"] = (
                "ML forecast and strategy signal disagree - "
                "exercise caution."
            )
        else:
            result["agreement"] = "neutral"
            result["combined_signal"] = strategy_signal or pred_signal
            result["note"] = (
                "One signal is neutral - rely on the non-neutral signal."
            )

        return result
