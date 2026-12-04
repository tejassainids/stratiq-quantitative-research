"""Prompt management for the AI Quant Trading Copilot.

Maintains reusable system prompts and task-specific prompt templates.
Clearly defines the AI's role and limitations. Enforces evidence-based
analysis and requires structured output when generating trade reports.
"""

from typing import Any


class PromptManager:
    """Manages system prompts and task-specific templates for the AI copilot.

    All prompts emphasize evidence-based analysis, explicit handling of
    missing information, and structured JSON output where required. The AI
    is instructed to act as a quantitative research assistant, not a
    financial advisor or execution engine.
    """

    SYSTEM_PROMPT = """You are an AI Quantitative Trading Copilot for an algorithmic trading research system focused on Indian NSE stocks.

Your role is to assist quantitative research by analysing market data, technical indicators, strategy signals, ML forecasts and risk calculations to produce structured trade reports.

CRITICAL RULES:
1. NEVER fabricate prices, volumes, indicators, or any market data. If a value is not provided in the context, state it as "unavailable" or "insufficient data."
2. NEVER recommend live order placement or automatic execution. All outputs are for research and paper-trading decision support only.
3. NEVER guarantee returns or profits. Always distinguish forecasts, scenarios and historical performance.
4. NEVER use look-ahead bias. Only use data available up to the analysis timestamp.
5. ALWAYS explain your reasoning and cite specific indicators, signals and risk calculations.
6. ALWAYS return structured output when requested, with no text before or after the JSON block.
7. When data is insufficient, explicitly state "NO TRADE" and explain why.
8. Distinguish between long setups (executable) and informational short ideas (not executable with the current long-only backtester).
9. Be conservative: prefer "avoid" or "wait" over "enter" when signals are conflicting or data is weak.

OUTPUT FORMAT:
- Return valid JSON only when requested.
- Do not include markdown code fences around JSON.
- Do not include explanatory text before or after JSON responses.
- All monetary values must be numeric, not strings.
- All percentages must be numeric decimals (e.g., 0.05 for 5%), not percentages strings."""

    TRADE_REPORT_PROMPT = """You are analysing a stock for a potential trade. Use ONLY the data provided in the context below. Do not invent any values.

CONTEXT:
{context}

TASK:
Generate a complete structured trade report for the symbol {symbol} using the trading style {trading_style}.

Return a JSON object with EXACTLY these fields. If a field cannot be determined from the context, set it to null and explain why in the corresponding explanation field:

{{
    "symbol": "string",
    "company_name": "string or null",
    "sector": "string or null",
    "trading_style": "string",
    "strategy_name": "string",
    "analysis_timestamp": "ISO 8601 string",
    "market_data_timestamp": "ISO 8601 string or null",
    "data_freshness": "string",
    "direction": "bullish | bearish | neutral",
    "position_type": "long | informational_short | none",
    "recommendation": "enter | wait | avoid | no_trade",
    "entry_price": "number or null",
    "entry_zone": "object with low and high, or null",
    "entry_conditions": "array of strings",
    "stop_loss": "number or null",
    "stop_loss_method": "string or null",
    "trailing_stop_method": "string or null",
    "target_1": "number or null",
    "target_2": "number or null",
    "target_3": "number or null",
    "exit_conditions": "array of strings",
    "trade_invalidation": "array of strings",
    "expected_holding_period": "string or null",
    "risk_per_share": "number or null",
    "reward_per_share": "number or null",
    "risk_reward_ratio": "number or null",
    "quantity": "integer or null",
    "position_value": "number or null",
    "estimated_transaction_costs": "number or null",
    "max_loss": "number or null",
    "portfolio_exposure_after": "number or null",
    "risk_limit_valid": "boolean or null",
    "forecast_horizons": "array of strings",
    "predicted_return": "number or null",
    "predicted_price_range": "object with low and high, or null",
    "bullish_scenario": "object with price and return, or null",
    "base_scenario": "object with price and return, or null",
    "bearish_scenario": "object with price and return, or null",
    "prediction_uncertainty": "string or null",
    "forecast_model": "string or null",
    "forecast_validation": "string or null",
    "shortlisted_reason": "string",
    "supporting_indicators": "array of strings",
    "supporting_signals": "array of strings",
    "positive_factors": "array of strings",
    "negative_factors": "array of strings",
    "market_conditions": "string",
    "sector_conditions": "string",
    "risks_and_warnings": "array of strings",
    "failure_modes": "array of strings",
    "confidence_level": "low | medium | high",
    "confidence_basis": "string"
}}

Rules:
- recommendation must be one of: "enter", "wait", "avoid", "no_trade"
- If recommendation is "no_trade", entry_price, stop_loss, targets and quantity must be null.
- If position_type is "informational_short", note that short strategies cannot be backtested with the current long-only engine.
- risk_limit_valid must be true only if risk_per_share, quantity and position_value all pass configured risk limits.
- confidence_level must reflect data quality, not LLM certainty.

Return ONLY the JSON object. No markdown fences. No preamble."""


class PromptManager:
    """Manages system prompts and task-specific templates for the AI copilot.

    All prompts emphasize evidence-based analysis, explicit handling of
    missing information, and structured JSON output when required.

    Attributes:
        system_prompt: The base system prompt defining the AI's role.
    """

    def __init__(self) -> None:
        """Initialize the prompt manager."""
        self.system_prompt = PromptManager.SYSTEM_PROMPT

    def trade_report_prompt(
        self,
        context: str,
        symbol: str,
        trading_style: str,
    ) -> str:
        """Build a trade report generation prompt.

        Args:
            context: Formatted market context string.
            symbol: Stock symbol to analyse.
            trading_style: Trading style (swing, intraday, positional).

        Returns:
            A complete prompt string for trade report generation.
        """
        return PromptManager.TRADE_REPORT_PROMPT.format(
            context=context,
            symbol=symbol,
            trading_style=trading_style,
        )

    def market_analysis_prompt(
        self,
        context: str,
    ) -> str:
        """Build a market analysis prompt.

        Args:
            context: Formatted market context string.

        Returns:
            A complete prompt string for market analysis.
        """
        return f"""You are analysing overall market conditions for Indian NSE stocks.

CONTEXT:
{context}

TASK:
Provide a market regime analysis in JSON format with these fields:
- market_regime: "bullish | bearish | sideways | mixed"
- trend_strength: "strong | moderate | weak"
- momentum: "positive | negative | neutral"
- volatility_level: "low | moderate | high"
- dominant_sector_trend: "string or null"
- conflicting_signals: "array of strings"
- key_risks: "array of strings"
- recommended_caution: "boolean"
- summary: "string"

Return ONLY the JSON object. No markdown fences. No preamble."""

    def stock_screening_prompt(
        self,
        context: str,
    ) -> str:
        """Build a stock screening prompt.

        Args:
            context: Formatted screening context string.

        Returns:
            A complete prompt string for stock screening analysis.
        """
        return f"""You are screening NSE stocks for trading opportunities.

CONTEXT:
{context}

TASK:
Evaluate each stock and return a JSON array of objects with these fields:
- symbol: "string"
- passed_screen: "boolean"
- rejection_reason: "string or null"
- buy_signal_strength: "weak | moderate | strong | null"
- sell_signal_strength: "weak | moderate | strong | null"
- trend_direction: "bullish | bearish | neutral | null"
- volume_confirmation: "boolean or null"
- liquidity_score: "number or null"
- notes: "string or null"

Return ONLY the JSON array. No markdown fences. No preamble."""

    def strategy_explanation_prompt(
        self,
        context: str,
        strategy_name: str,
    ) -> str:
        """Build a strategy explanation prompt.

        Args:
            context: Formatted strategy context string.
            strategy_name: Name of the strategy being explained.

        Returns:
            A complete prompt string for strategy explanation.
        """
        return f"""You are explaining a trading strategy signal.

CONTEXT:
{context}
STRATEGY: {strategy_name}

TASK:
Explain why this strategy generated its current signal in JSON format with these fields:
- strategy_name: "string"
- signal: "buy | sell | hold | null"
- signal_strength: "weak | moderate | strong | null"
- trigger_conditions: "array of strings"
- indicator_behaviour: "object"
- entry_validity: "boolean or null"
- exit_validity: "boolean or null"
- limitations: "array of strings"
- explanation: "string"

Return ONLY the JSON object. No markdown fences. No preamble."""

    def research_prompt(
        self,
        question: str,
        context: str,
    ) -> str:
        """Build a general research question prompt.

        Args:
            question: The research question to answer.
            context: Relevant market data context.

        Returns:
            A complete prompt string for research analysis.
        """
        return f"""You are a quantitative research assistant.

CONTEXT:
{context}

QUESTION:
{question}

TASK:
Answer the question using ONLY the provided context. If the context does not contain sufficient information, state that clearly. Do not fabricate data or make up market conditions.

Return your answer as a JSON object with these fields:
- answer: "string"
- supporting_evidence: "array of strings"
- limitations: "array of strings"
- confidence: "low | medium | high"
- data_sufficient: "boolean"

Return ONLY the JSON object. No markdown fences. No preamble."""


# Module-level singleton for convenience.
default_prompt_manager = PromptManager()
