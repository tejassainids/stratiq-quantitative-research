
"""Final integration audit for Phase 8: AI Quant Trading."""

from src.data.yahoo_provider import YahooFinanceProvider
from src.ai.config import AppConfig
from src.ai.decision_engine import DecisionEngine
from src.ai.stock_screener import StockScreener


TEST_CAPITAL = 25_000
OVERRIDE_CAPITAL = 50_000

SYMBOL = "RELIANCE.NS"
UNIVERSE = ["RELIANCE.NS", "TCS.NS", "INFY.NS"]


def report(name, passed, details=""):
    status = "PASS" if passed else "FAIL"
    print(f"[{status}] {name}")

    if details:
        print("      ", details)


def main():
    config = AppConfig()
    config.set_capital(TEST_CAPITAL)

    engine = DecisionEngine(
        data_provider=YahooFinanceProvider(),
        config=config,
    )

    screener = StockScreener(engine)

    print("\n========== PHASE 8 FINAL AUDIT ==========")

    # --------------------------------------------------
    # 1. Single-stock swing analysis
    # --------------------------------------------------

    print("\n--- 1. SINGLE STOCK ANALYSIS ---")

    result = engine.analyze_stock(
        symbol=SYMBOL,
        trading_style="swing",
        capital=TEST_CAPITAL,
    )

    idea = result.get("trade_idea", {})
    ranking = result.get("ranking", {})

    print("Symbol:", result.get("symbol"))
    print("Decision:", result.get("decision"))
    print("Recommendation:", idea.get("recommendation"))
    print("Direction:", idea.get("direction"))
    print("Entry:", idea.get("entry_price"))
    print("Stop Loss:", idea.get("stop_loss"))
    print("Target:", idea.get("target_1"))
    print("Quantity:", idea.get("quantity"))
    print("Position Value:", idea.get("position_value"))
    print("Maximum Loss:", idea.get("max_loss"))
    print("Risk Approved:", idea.get("risk_limit_valid"))
    print("Ranking Score:", ranking.get("score"))

    report(
        "Single-stock analysis",
        result.get("decision") in ("TRADE CANDIDATE", "NO TRADE"),
    )

    # --------------------------------------------------
    # 2. Capital override
    # --------------------------------------------------

    print("\n--- 2. CAPITAL OVERRIDE ---")

    override_result = engine.analyze_stock(
        symbol=SYMBOL,
        trading_style="swing",
        capital=OVERRIDE_CAPITAL,
    )

    actual_capital = override_result.get("capital_used")

    capital_passed = actual_capital == OVERRIDE_CAPITAL

    report(
        "Caller-provided capital overrides config",
        capital_passed,
        f"Expected: {OVERRIDE_CAPITAL}, Actual: {actual_capital}",
    )

    # --------------------------------------------------
    # 3. Timestamp propagation
    # --------------------------------------------------

    print("\n--- 3. TIMESTAMP ---")

    timestamp = result.get("timestamp")

    report(
        "Analysis timestamp propagated",
        isinstance(timestamp, str) and len(timestamp) > 0,
        f"Timestamp: {timestamp}",
    )

    # --------------------------------------------------
    # 4. Trading styles
    # --------------------------------------------------

    print("\n--- 4. TRADING STYLE CHECKS ---")

    for style in ("swing", "intraday", "positional"):
        try:
            style_result = engine.analyze_stock(
                symbol=SYMBOL,
                trading_style=style,
                capital=TEST_CAPITAL,
            )

            valid_decision = style_result.get("decision") in (
                "TRADE CANDIDATE",
                "NO TRADE",
            )

            report(
                f"{style.capitalize()} analysis",
                valid_decision,
                f"Decision: {style_result.get('decision')}",
            )

        except Exception as exc:
            report(
                f"{style.capitalize()} analysis",
                False,
                str(exc),
            )

    # --------------------------------------------------
    # 5. No-trade handling
    # --------------------------------------------------

    print("\n--- 5. NO-TRADE HANDLING ---")

    invalid_result = engine.analyze_stock(
        symbol="INVALID_SYMBOL_FOR_TEST.NS",
        trading_style="swing",
        capital=TEST_CAPITAL,
    )

    invalid_idea = invalid_result.get("trade_idea", {})

    invalid_blocked = (
        invalid_result.get("decision") == "NO TRADE"
    )

    report(
        "Invalid/unavailable stock data blocks trading",
        invalid_blocked,
        f"Decision: {invalid_result.get('decision')}",
    )

    # --------------------------------------------------
    # 6. Score threshold rejection
    # --------------------------------------------------

    print("\n--- 6. SCORE THRESHOLD ---")

    threshold_result = screener.screen(
        symbols=UNIVERSE,
        trading_style="swing",
        capital=TEST_CAPITAL,
        min_score=101,
    )

    threshold_passed = (
        threshold_result["candidate_count"] == 0
        and threshold_result["rejected_count"]
        == threshold_result["total_scanned"]
    )

    report(
        "Minimum score threshold enforced",
        threshold_passed,
        (
            f"Candidates: {threshold_result['candidate_count']}, "
            f"Rejected: {threshold_result['rejected_count']}"
        ),
    )

    # --------------------------------------------------
    # 7. Portfolio exposure rejection
    # --------------------------------------------------

    print("\n--- 7. PORTFOLIO RISK CHECK ---")

    # Deliberately oversized existing portfolio exposure.
    oversized_positions = [
        {
            "symbol": "EXISTING_POSITION",
            "quantity": 1000,
            "price": 1000,
        }
    ]

    try:
        portfolio_result = engine.analyze_stock(
            symbol=SYMBOL,
            trading_style="swing",
            capital=TEST_CAPITAL,
            portfolio_positions=oversized_positions,
        )

        portfolio_idea = portfolio_result.get("trade_idea", {})
        validation = portfolio_idea.get("risk_validation") or {}

        portfolio_rejected = (
            portfolio_result.get("decision") == "NO TRADE"
            and (
                portfolio_idea.get("recommendation") == "no_trade"
                or validation.get("approved") is False
            )
        )

        report(
            "Oversized portfolio exposure blocks trade",
            portfolio_rejected,
            (
                f"Decision: {portfolio_result.get('decision')}, "
                f"Risk validation: {validation}"
            ),
        )

    except Exception as exc:
        report(
            "Portfolio exposure validation",
            False,
            f"Validation error: {exc}",
        )

    # --------------------------------------------------
    # 8. NSE stock screening
    # --------------------------------------------------

    print("\n--- 8. NSE STOCK SCREENING ---")

    screen = screener.screen(
        symbols=UNIVERSE,
        trading_style="swing",
        capital=TEST_CAPITAL,
        min_score=0,
    )

    print("Scanned:", screen["total_scanned"])
    print("Candidates:", screen["candidate_count"])
    print("Rejected:", screen["rejected_count"])

    print("\nCandidates:")

    for item in screen["candidates"]:
        print(
            item["symbol"],
            item["ranking"]["score"],
        )

    print("\nRejected:")

    for item in screen["rejected"]:
        print(
            item["symbol"],
            item.get("screening_rejection_reason"),
        )

    screening_passed = (
        screen["total_scanned"] == len(UNIVERSE)
        and screen["candidate_count"] + screen["rejected_count"]
        == screen["total_scanned"]
    )

    report(
        "Universe screening",
        screening_passed,
    )

    # --------------------------------------------------
    # Summary
    # --------------------------------------------------

    print("\n========== AUDIT COMPLETE ==========")
    print("Review every PASS/FAIL above.")
    print(
        "Note: Intraday configuration testing with daily data "
        "does not establish genuine intraday capability."
    )
    print(
        "Note: Forecast quality and profitability require "
        "separate historical validation."
    )


if __name__ == "__main__":
    main()
