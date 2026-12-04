"""Market analyst for the AI Quant Trading Copilot.

Analyses market conditions using quantitative data from existing project
modules. Identifies bullish, bearish and sideways regimes, evaluates
momentum and volatility, and detects conflicting signals. All analysis is
based on supplied data only - no fabricated market conditions.
"""

from typing import Any


class MarketAnalyst:
    """Analyses market conditions from quantitative data.

    Uses indicator values, strategy signals and price action to determine
    the current market regime, trend strength, momentum and volatility.
    Identifies conflicting signals and provides a plain-language summary
    of the market environment.

    Attributes:
        context: Market context dictionary from ContextBuilder.
    """

    def __init__(self, context: dict) -> None:
        """Initialize the market analyst.

        Args:
            context: Market context dictionary containing indicators,
                strategies and OHLCV data.
        """
        self.context = context or {}
        self.indicators = self.context.get("indicators") or {}
        self.strategies = self.context.get("strategies") or {}
        self.ohlcv = self.context.get("ohlcv") or {}

    def analyse_market_regime(self) -> dict:
        """Determine the current market regime.

        Uses SMA/EMA relationships, RSI levels and MACD signals to classify
        the market as bullish, bearish, sideways or mixed.

        Returns:
            Dictionary with regime classification and supporting evidence.
        """
        close_price = self.ohlcv.get("close") if self.ohlcv else None

        sma_20 = None
        sma_50 = None
        rsi = None
        macd_hist = None

        if self.indicators:
            sma_20_val = self.indicators.get("sma_20", {})
            sma_20 = sma_20_val.get("current") if isinstance(sma_20_val, dict) else None
            sma_50_val = self.indicators.get("sma_50", {})
            sma_50 = sma_50_val.get("current") if isinstance(sma_50_val, dict) else None
            rsi_val = self.indicators.get("rsi_14", {})
            rsi = rsi_val.get("current") if isinstance(rsi_val, dict) else None
            macd_val = self.indicators.get("macd", {})
            macd_hist = (
                macd_val.get("histogram")
                if isinstance(macd_val, dict)
                else None
            )

        signals: list[str] = []
        bullish_count = 0
        bearish_count = 0

        # Price vs SMA20
        if close_price is not None and sma_20 is not None:
            if close_price > sma_20:
                signals.append("Price above SMA20 (short-term bullish)")
                bullish_count += 1
            else:
                signals.append("Price below SMA20 (short-term bearish)")
                bearish_count += 1

        # SMA20 vs SMA50
        if sma_20 is not None and sma_50 is not None:
            if sma_20 > sma_50:
                signals.append("SMA20 above SMA50 (medium-term bullish)")
                bullish_count += 1
            else:
                signals.append("SMA20 below SMA50 (medium-term bearish)")
                bearish_count += 1

        # RSI
        if rsi is not None:
            if rsi > 70:
                signals.append(f"RSI {rsi:.1f} - overbought (bearish bias)")
                bearish_count += 1
            elif rsi < 30:
                signals.append(f"RSI {rsi:.1f} - oversold (bullish bias)")
                bullish_count += 1
            else:
                signals.append(f"RSI {rsi:.1f} - neutral zone")

        # MACD histogram
        if macd_hist is not None:
            if macd_hist > 0:
                signals.append("MACD histogram positive (bullish momentum)")
                bullish_count += 1
            else:
                signals.append("MACD histogram negative (bearish momentum)")
                bearish_count += 1

        # Determine regime
        if bullish_count > bearish_count:
            regime = "bullish"
        elif bearish_count > bullish_count:
            regime = "bearish"
        else:
            regime = "sideways"

        # Determine trend strength
        total_signals = bullish_count + bearish_count
        if total_signals >= 4:
            strength = "strong"
        elif total_signals >= 2:
            strength = "moderate"
        else:
            strength = "weak"

        return {
            "market_regime": regime,
            "trend_strength": strength,
            "bullish_signals": bullish_count,
            "bearish_signals": bearish_count,
            "signals": signals,
        }

    def analyse_momentum(self) -> dict:
        """Analyse price momentum.

        Uses RSI, MACD and recent price changes to assess momentum
        direction and strength.

        Returns:
            Dictionary with momentum assessment.
        """
        rsi = None
        macd_hist = None
        if self.indicators:
            rsi_val = self.indicators.get("rsi_14", {})
            rsi = rsi_val.get("current") if isinstance(rsi_val, dict) else None
            macd_val = self.indicators.get("macd", {})
            macd_hist = (
                macd_val.get("histogram")
                if isinstance(macd_val, dict)
                else None
            )

        signals: list[str] = []
        score = 0

        if rsi is not None:
            if rsi > 60:
                signals.append(f"RSI {rsi:.1f} - bullish momentum")
                score += 1
            elif rsi < 40:
                signals.append(f"RSI {rsi:.1f} - bearish momentum")
                score -= 1
            else:
                signals.append(f"RSI {rsi:.1f} - neutral")

        if macd_hist is not None:
            if macd_hist > 0:
                signals.append("MACD histogram rising - positive momentum")
                score += 1
            elif macd_hist < 0:
                signals.append("MACD histogram falling - negative momentum")
                score -= 1
            else:
                signals.append("MACD histogram flat - neutral momentum")

        if score > 0:
            momentum = "positive"
        elif score < 0:
            momentum = "negative"
        else:
            momentum = "neutral"

        return {
            "momentum": momentum,
            "momentum_score": score,
            "signals": signals,
        }

    def analyse_volatility(self) -> dict:
        """Analyse volatility using ATR and price range.

        Returns:
            Dictionary with volatility assessment.
        """
        atr = None
        close = None
        high = None
        low = None

        if self.indicators:
            atr_val = self.indicators.get("atr_14", {})
            atr = atr_val.get("current") if isinstance(atr_val, dict) else None

        if self.ohlcv:
            close = self.ohlcv.get("close")
            high = self.ohlcv.get("high")
            low = self.ohlcv.get("low")

        signals: list[str] = []

        # ATR as percentage of price
        atr_pct = None
        if atr is not None and close is not None and close > 0:
            atr_pct = (atr / close) * 100
            signals.append(f"ATR14 = {atr:.2f} ({atr_pct:.2f}% of price)")

        # Daily range
        daily_range_pct = None
        if high is not None and low is not None and close is not None and close > 0:
            daily_range_pct = ((high - low) / close) * 100
            signals.append(f"Daily range = {daily_range_pct:.2f}% of close")

        # Volatility classification
        if atr_pct is not None:
            if atr_pct > 3.0:
                vol_level = "high"
            elif atr_pct > 1.5:
                vol_level = "moderate"
            else:
                vol_level = "low"
        else:
            vol_level = "unknown"

        return {
            "volatility_level": vol_level,
            "atr": atr,
            "atr_pct_of_price": atr_pct,
            "daily_range_pct": daily_range_pct,
            "signals": signals,
        }

    def detect_conflicting_signals(self) -> list[str]:
        """Detect conflicting signals across indicators and strategies.

        Returns:
            List of conflict descriptions.
        """
        conflicts: list[str] = []

        # Check strategy conflicts
        if self.strategies:
            signals: dict[str, float | None] = {}
            for name, data in self.strategies.items():
                if isinstance(data, dict):
                    sig = data.get("latest_signal")
                    signals[name] = sig

            buy_strategies = [
                name for name, sig in signals.items() if sig == 1
            ]
            sell_strategies = [
                name for name, sig in signals.items() if sig == -1
            ]

            if buy_strategies and sell_strategies:
                conflicts.append(
                    f"Conflicting strategy signals: "
                    f"{', '.join(buy_strategies)} say buy, "
                    f"{', '.join(sell_strategies)} say sell"
                )

        # Check RSI vs price trend conflict
        if self.indicators and self.ohlcv:
            rsi_val = self.indicators.get("rsi_14", {})
            rsi = rsi_val.get("current") if isinstance(rsi_val, dict) else None
            close = self.ohlcv.get("close")
            sma_20_val = self.indicators.get("sma_20", {})
            sma_20 = (
                sma_20_val.get("current")
                if isinstance(sma_20_val, dict)
                else None
            )

            if rsi is not None and close is not None and sma_20 is not None:
                if close > sma_20 and rsi < 30:
                    conflicts.append(
                        "Price above SMA20 but RSI oversold - "
                        "possible oversold bounce or weakening trend"
                    )
                if close < sma_20 and rsi > 70:
                    conflicts.append(
                        "Price below SMA20 but RSI overbought - "
                        "possible oversold bounce or weakening downtrend"
                    )

        return conflicts

    def analyse(self) -> dict:
        """Run all market analyses and return a combined result.

        Returns:
            Dictionary with regime, momentum, volatility, conflicts and
            summary.
        """
        regime = self.analyse_market_regime()
        momentum = self.analyse_momentum()
        volatility = self.analyse_volatility()
        conflicts = self.detect_conflicting_signals()

        # Overall caution assessment
        caution = False
        caution_reasons: list[str] = []
        if regime["market_regime"] == "bearish":
            caution = True
            caution_reasons.append("Market regime is bearish")
        if volatility["volatility_level"] == "high":
            caution = True
            caution_reasons.append("High volatility environment")
        if conflicts:
            caution = True
            caution_reasons.append(
                f"{len(conflicts)} conflicting signal(s) detected"
            )

        return {
            "market_regime": regime,
            "momentum": momentum,
            "volatility": volatility,
            "conflicting_signals": conflicts,
            "recommended_caution": caution,
            "caution_reasons": caution_reasons,
            "summary": self._build_summary(
                regime, momentum, volatility, conflicts, caution
            ),
        }

    def _build_summary(
        self,
        regime: dict,
        momentum: dict,
        volatility: dict,
        conflicts: list[str],
        caution: bool,
    ) -> str:
        """Build a plain-language summary of the market environment."""
        parts: list[str] = []
        parts.append(
            f"Market regime: {regime['market_regime']} "
            f"({regime['trend_strength']} trend strength)"
        )
        parts.append(
            f"Momentum: {momentum['momentum']} "
            f"(score: {momentum['momentum_score']})"
        )
        parts.append(
            f"Volatility: {volatility['volatility_level']}"
        )
        if conflicts:
            parts.append(
                f"{len(conflicts)} conflicting signal(s) detected"
            )
        if caution:
            parts.append("Exercise caution - multiple risk factors present")
        else:
            parts.append("No major caution flags detected")

        return ". ".join(parts) + "."
