
"""NSE stock universe screener."""

import math
from typing import Any


class StockScreener:
    """Screen supplied symbols using the quantitative decision engine."""

    def __init__(self, decision_engine):
        self.decision_engine = decision_engine

    @staticmethod
    def _valid_score(value) -> bool:
        try:
            score = float(value)
            return math.isfinite(score)
        except (TypeError, ValueError):
            return False

    def screen(
        self,
        symbols: list[str],
        trading_style: str = "swing",
        capital: float | None = None,
        min_score: float = 0,
        portfolio_positions: list | None = None,
    ) -> dict:
        """Screen stocks and separate approved candidates from rejections."""

        if not isinstance(symbols, list):
            raise TypeError("symbols must be a list of stock symbols.")

        if not self._valid_score(min_score):
            raise ValueError("min_score must be a finite number.")

        min_score = float(min_score)

        if not symbols:
            return {
                "total_scanned": 0,
                "candidate_count": 0,
                "rejected_count": 0,
                "candidates": [],
                "rejected": [],
                "trading_style": trading_style,
                "min_score": min_score,
                "message": "No stock symbols supplied.",
            }

        # Remove blank symbols and duplicate entries.
        cleaned_symbols = []
        seen = set()

        for symbol in symbols:
            if not isinstance(symbol, str) or not symbol.strip():
                continue

            normalized = symbol.strip().upper()

            if normalized not in seen:
                cleaned_symbols.append(normalized)
                seen.add(normalized)

        if not cleaned_symbols:
            return {
                "total_scanned": 0,
                "candidate_count": 0,
                "rejected_count": 0,
                "candidates": [],
                "rejected": [],
                "trading_style": trading_style,
                "min_score": min_score,
                "message": "No valid stock symbols supplied.",
            }

        results = self.decision_engine.analyze_universe(
            symbols=cleaned_symbols,
            trading_style=trading_style,
            capital=capital,
            portfolio_positions=portfolio_positions,
        )

        candidates = []
        rejected = []

        for item in results:
            ranking = item.get("ranking") or {}
            idea = item.get("trade_idea") or {}

            score = ranking.get("score")
            eligible = bool(ranking.get("eligible", False))

            risk_approved = bool(
                idea.get("risk_limit_valid", False)
                and (idea.get("risk_validation") or {}).get(
                    "approved", False
                )
            )

            decision_approved = (
                item.get("decision") == "TRADE CANDIDATE"
                and idea.get("recommendation") == "enter"
                and eligible
                and risk_approved
            )

            if not decision_approved:
                item["screening_rejection_reason"] = (
                    "Trade did not pass the decision engine's "
                    "independent risk and eligibility checks."
                )
                rejected.append(item)
                continue

            if not self._valid_score(score):
                item["screening_rejection_reason"] = (
                    "Ranking score is missing or invalid."
                )
                rejected.append(item)
                continue

            score = float(score)

            if score < min_score:
                item["screening_rejection_reason"] = (
                    f"Score {score:.2f} is below the minimum "
                    f"required score of {min_score:.2f}."
                )
                rejected.append(item)
                continue

            candidates.append(item)

        # Highest-ranked candidates first.
        candidates.sort(
            key=lambda item: float(item["ranking"]["score"]),
            reverse=True,
        )

        return {
            "total_scanned": len(cleaned_symbols),
            "candidate_count": len(candidates),
            "rejected_count": len(rejected),
            "candidates": candidates,
            "rejected": rejected,
            "trading_style": trading_style,
            "min_score": min_score,
        }
