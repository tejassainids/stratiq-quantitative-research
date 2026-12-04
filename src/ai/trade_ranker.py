
"""Evidence-based ranking of risk-approved trade opportunities."""

from typing import Any


class TradeRanker:
    """Rank approved trades without inventing missing evidence."""

    WEIGHTS = {
        "strategy": 0.30,
        "risk_reward": 0.20,
        "liquidity": 0.15,
        "data_quality": 0.15,
        "trend": 0.20,
    }

    def __init__(self, config: Any = None):
        self.config = config

    @staticmethod
    def _number(value):
        try:
            number = float(value)
            if number == number and abs(number) != float("inf"):
                return number
        except (TypeError, ValueError):
            pass
        return None

    @staticmethod
    def _bounded(value):
        return max(0.0, min(100.0, value))

    def _strategy_score(self, strategies):
        names = [
            "MovingAverageCrossoverStrategy",
            "RSIStrategy",
            "TrendFollowingStrategy",
        ]

        signals = []

        for name in names:
            strategy = strategies.get(name, {})
            signal = self._number(strategy.get("latest_signal"))

            if signal is not None:
                signals.append(signal)

        if not signals:
            return None

        bullish = sum(signal == 1 for signal in signals)

        return bullish / len(signals) * 100.0

    def _liquidity_score(self, liquidity):
        relative_volume = self._number(
            liquidity.get("relative_volume")
        )

        if relative_volume is None or relative_volume <= 0:
            return None

        # 1x average volume = 50; 2x or more = 100.
        return self._bounded(relative_volume * 50.0)

    def _trend_score(self, indicators):
        evidence = []

        sma20 = self._number(
            (indicators.get("sma_20") or {}).get("current")
        )
        sma50 = self._number(
            (indicators.get("sma_50") or {}).get("current")
        )

        ema10 = self._number(
            (indicators.get("ema_10") or {}).get("current")
        )
        ema20 = self._number(
            (indicators.get("ema_20") or {}).get("current")
        )

        macd = indicators.get("macd") or {}
        histogram = self._number(macd.get("histogram"))

        rsi_data = indicators.get("rsi_14") or {}
        rsi = self._number(rsi_data.get("current"))

        if sma20 is not None and sma50 is not None:
            evidence.append(100.0 if sma20 > sma50 else 0.0)

        if ema10 is not None and ema20 is not None:
            evidence.append(100.0 if ema10 > ema20 else 0.0)

        if histogram is not None:
            evidence.append(100.0 if histogram > 0 else 0.0)

        if rsi is not None:
            # Avoid treating extreme overbought readings as strong trend.
            evidence.append(
                100.0 if 50 <= rsi <= 70
                else 50.0 if 30 <= rsi < 50
                else 0.0
            )

        if not evidence:
            return None

        return sum(evidence) / len(evidence)

    def rank_trade(self, trade: dict) -> dict:
        if not isinstance(trade, dict):
            return {
                "symbol": None,
                "score": 0.0,
                "rank": None,
                "decision": "NO TRADE",
                "eligible": False,
                "reasons": ["Invalid trade proposal."],
            }

        risk = trade.get("risk_validation") or {}

        approved = (
            risk.get("approved") is True
            and trade.get("risk_limit_valid") is True
            and trade.get("recommendation") == "enter"
        )

        if not approved:
            return {
                "symbol": trade.get("symbol"),
                "score": 0.0,
                "rank": None,
                "decision": "NO TRADE",
                "eligible": False,
                "scores": {},
                "reasons": (
                    risk.get("violations", [])
                    + ["Mandatory risk approval was not obtained."]
                ),
                "risk_approved": False,
            }

        scores = {}

        # Strategy agreement.
        strategy_score = self._strategy_score(
            trade.get("strategies") or {}
        )

        if strategy_score is not None:
            scores["strategy"] = strategy_score

        # Reward-to-risk.
        rr = self._number(trade.get("risk_reward_ratio"))

        if rr is not None and rr > 0:
            scores["risk_reward"] = self._bounded(
                rr / 3.0 * 100.0
            )

        # Data quality.
        quality = trade.get("data_quality")

        if quality is not None:
            scores["data_quality"] = (
                100.0 if quality == "valid" else 0.0
            )

        # Relative volume.
        liquidity_score = self._liquidity_score(
            trade.get("liquidity") or {}
        )

        if liquidity_score is not None:
            scores["liquidity"] = liquidity_score

        # Technical trend.
        trend_score = self._trend_score(
            trade.get("indicators") or {}
        )

        if trend_score is not None:
            scores["trend"] = trend_score

        # Renormalize only across available evidence.
        available_weight = sum(
            self.WEIGHTS[key] for key in scores
        )

        if available_weight <= 0:
            return {
                "symbol": trade.get("symbol"),
                "score": 0.0,
                "rank": None,
                "decision": "NO TRADE",
                "eligible": False,
                "scores": scores,
                "reasons": ["Insufficient evidence to rank this trade."],
                "risk_approved": True,
            }

        total = sum(
            scores[key] * self.WEIGHTS[key]
            for key in scores
        ) / available_weight

        reasons = [
            f"{key.replace('_', ' ').title()} score: {value:.1f}."
            for key, value in scores.items()
        ]

        reasons.append(
            "Independent risk controller approved this trade."
        )

        return {
            "symbol": trade.get("symbol"),
            "score": round(total, 2),
            "rank": None,
            "decision": "TRADE CANDIDATE",
            "eligible": True,
            "scores": scores,
            "weights_used": {
                key: self.WEIGHTS[key] / available_weight
                for key in scores
            },
            "ml_forecast_included": False,
            "reasons": reasons,
            "risk_approved": True,
        }

    def rank_trades(self, trades: list[dict]) -> list[dict]:
        results = [self.rank_trade(trade) for trade in trades]

        eligible = [
            item for item in results if item["eligible"]
        ]

        eligible.sort(
            key=lambda item: item["score"],
            reverse=True,
        )

        for index, item in enumerate(eligible, start=1):
            item["rank"] = index

        return results

    def rank(self, trades):
        if isinstance(trades, dict):
            return self.rank_trade(trades)

        return self.rank_trades(trades)


default_trade_ranker = TradeRanker()

