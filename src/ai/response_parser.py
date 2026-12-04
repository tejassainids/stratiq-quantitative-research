"""Response parser for the AI Quant Trading Copilot.

Parses and validates AI responses from the Ollama/Nemotron model.
Handles malformed JSON and incomplete responses. Validates expected
fields and data types. Rejects invalid or unsupported trade
recommendations. Never treats free-form AI text as executable orders.
"""

import json
import re
from typing import Any


class ResponseParseError(Exception):
    """Raised when an AI response cannot be parsed or validated."""


class ResponseParser:
    """Parses and validates AI responses from the Ollama model.

    Ensures that AI responses conform to expected JSON schemas and
    data types. Never treats free-form AI text as executable orders.
    All invalid responses are rejected with descriptive errors.
    """

    VALID_RECOMMENDATIONS = {"enter", "wait", "avoid", "no_trade"}
    VALID_DIRECTIONS = {"bullish", "bearish", "neutral"}
    VALID_POSITION_TYPES = {"long", "informational_short", "none"}
    VALID_CONFIDENCE = {"low", "medium", "high"}

    @staticmethod
    def extract_json(raw_text: str) -> str:
        """Extract a JSON object or array from raw text.

        Strips markdown code fences and any surrounding text to isolate
        the JSON content.

        Args:
            raw_text: Raw text response from the AI model.

        Returns:
            The extracted JSON string.

        Raises:
            ResponseParseError: If no valid JSON can be extracted.
        """
        if not raw_text or not raw_text.strip():
            raise ResponseParseError("Empty response from AI model.")

        text = raw_text.strip()

        # Remove markdown code fences if present
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)

        # Try to find a JSON object or array
        text = text.strip()

        # Try parsing the entire text first
        try:
            json.loads(text)
            return text
        except json.JSONDecodeError:
            pass

        # Try to find the first { or [ and parse from there
        first_brace = text.find("{")
        first_bracket = text.find("[")

        start_idx = -1
        start_char = ""
        if first_brace != -1 and first_bracket != -1:
            if first_brace < first_bracket:
                start_idx = first_brace
                start_char = "{"
            else:
                start_idx = first_bracket
                start_char = "["
        elif first_brace != -1:
            start_idx = first_brace
            start_char = "{"
        elif first_bracket != -1:
            start_idx = first_bracket
            start_char = "]"
        else:
            raise ResponseParseError(
                "No JSON object or array found in AI response."
            )

        # Find matching closing brace/bracket
        end_char = "}" if start_char == "{" else "]"
        depth = 0
        end_idx = -1
        for i in range(start_idx, len(text)):
            if text[i] == start_char:
                depth += 1
            elif text[i] == end_char:
                depth -= 1
                if depth == 0:
                    end_idx = i
                    break

        if end_idx == -1:
            raise ResponseParseError(
                "Could not find matching closing bracket in JSON response."
            )

        json_str = text[start_idx : end_idx + 1]

        # Validate it's parseable
        try:
            json.loads(json_str)
        except json.JSONDecodeError as exc:
            raise ResponseParseError(
                f"Extracted JSON is invalid: {exc}"
            ) from exc

        return json_str

    @staticmethod
    def parse_json(raw_text: str) -> Any:
        """Parse raw AI response text into a Python object.

        Args:
            raw_text: Raw text response from the AI model.

        Returns:
            Parsed Python object (dict or list).

        Raises:
            ResponseParseError: If parsing fails.
        """
        json_str = ResponseParser.extract_json(raw_text)
        try:
            return json.loads(json_str)
        except json.JSONDecodeError as exc:
            raise ResponseParseError(
                f"Failed to parse AI response as JSON: {exc}"
            ) from exc

    @staticmethod
    def validate_trade_report(report: dict[str, Any]) -> dict[str, Any]:
        """Validate a trade report dictionary.

        Ensures all required fields are present with valid types and
        values. Missing fields are set to None. Invalid recommendations
        are rejected.

        Args:
            report: Parsed trade report dictionary.

        Returns:
            A validated and normalised trade report dictionary.

        Raises:
            ResponseParseError: If the report is missing required fields
                or contains invalid values.
        """
        if not isinstance(report, dict):
            raise ResponseParseError(
                "Trade report must be a JSON object, not "
                f"{type(report).__name__}."
            )

        # Required top-level fields
        required_fields = [
            "symbol",
            "trading_style",
            "strategy_name",
            "recommendation",
        ]
        for field in required_fields:
            if field not in report:
                raise ResponseParseError(
                    f"Trade report missing required field: {field}."
                )

        # Normalize missing fields to None
        optional_fields = [
            "company_name", "sector", "analysis_timestamp",
            "market_data_timestamp", "data_freshness",
            "direction", "position_type",
            "entry_price", "entry_zone", "entry_conditions",
            "stop_loss", "stop_loss_method", "trailing_stop_method",
            "target_1", "target_2", "target_3",
            "exit_conditions", "trade_invalidation",
            "expected_holding_period",
            "risk_per_share", "reward_per_share", "risk_reward_ratio",
            "quantity", "position_value",
            "estimated_transaction_costs", "max_loss",
            "portfolio_exposure_after", "risk_limit_valid",
            "forecast_horizons", "predicted_return",
            "predicted_price_range",
            "bullish_scenario", "base_scenario", "bearish_scenario",
            "prediction_uncertainty", "forecast_model",
            "forecast_validation",
            "shortlisted_reason", "supporting_indicators",
            "supporting_signals", "positive_factors",
            "negative_factors", "market_conditions",
            "sector_conditions", "risks_and_warnings",
            "failure_modes", "confidence_level",
            "confidence_basis",
        ]
        for field in optional_fields:
            if field not in report:
                report[field] = None

        # Validate recommendation
        recommendation = report.get("recommendation")
        if recommendation is not None:
            if recommendation not in ResponseParser.VALID_RECOMMENDATIONS:
                raise ResponseParseError(
                    f"Invalid recommendation: {recommendation}. "
                    f"Must be one of {ResponseParser.VALID_RECOMMENDATIONS}."
                )

        # Validate direction
        direction = report.get("direction")
        if direction is not None:
            if direction not in ResponseParser.VALID_DIRECTIONS:
                raise ResponseParseError(
                    f"Invalid direction: {direction}. "
                    f"Must be one of {ResponseParser.VALID_DIRECTIONS}."
                )

        # Validate position_type
        position_type = report.get("position_type")
        if position_type is not None:
            if position_type not in ResponseParser.VALID_POSITION_TYPES:
                raise ResponseParseError(
                    f"Invalid position_type: {position_type}. "
                    f"Must be one of {ResponseParser.VALID_POSITION_TYPES}."
                )

        # Validate confidence_level
        confidence = report.get("confidence_level")
        if confidence is not None:
            if confidence not in ResponseParser.VALID_CONFIDENCE:
                raise ResponseParseError(
                    f"Invalid confidence_level: {confidence}. "
                    f"Must be one of {ResponseParser.VALID_CONFIDENCE}."
                )

        # Validate numeric fields
        numeric_fields = [
            "entry_price", "stop_loss", "target_1", "target_2",
            "target_3", "risk_per_share", "reward_per_share",
            "risk_reward_ratio", "quantity", "position_value",
            "estimated_transaction_costs", "max_loss",
            "portfolio_exposure_after", "predicted_return",
        ]
        for field in numeric_fields:
            value = report.get(field)
            if value is not None:
                if not isinstance(value, (int, float)) or isinstance(
                    value, bool
                ):
                    raise ResponseParseError(
                        f"Field '{field}' must be numeric, "
                        f"got {type(value).__name__}."
                    )

        # Validate quantity is integer
        quantity = report.get("quantity")
        if quantity is not None:
            if not isinstance(quantity, int) or isinstance(quantity, bool):
                if isinstance(quantity, float) and quantity.is_integer():
                    report["quantity"] = int(quantity)
                else:
                    raise ResponseParseError(
                        f"Field 'quantity' must be an integer, "
                        f"got {type(quantity).__name__}."
                    )

        # Validate risk_limit_valid is boolean
        risk_valid = report.get("risk_limit_valid")
        if risk_valid is not None and not isinstance(risk_valid, bool):
            raise ResponseParseError(
                f"Field 'risk_limit_valid' must be boolean, "
                f"got {type(risk_valid).__name__}."
            )

        # Validate arrays
        array_fields = [
            "entry_conditions", "exit_conditions",
            "trade_invalidation", "forecast_horizons",
            "supporting_indicators", "supporting_signals",
            "positive_factors", "negative_factors",
            "risks_and_warnings", "failure_modes",
        ]
        for field in array_fields:
            value = report.get(field)
            if value is not None:
                if not isinstance(value, list):
                    raise ResponseParseError(
                        f"Field '{field}' must be an array, "
                        f"got {type(value).__name__}."
                    )

        # Validate entry_zone and predicted_price_range
        for field in ("entry_zone", "predicted_price_range"):
            value = report.get(field)
            if value is not None:
                if not isinstance(value, dict):
                    raise ResponseParseError(
                        f"Field '{field}' must be an object, "
                        f"got {type(value).__name__}."
                    )
                for subkey in ("low", "high"):
                    if subkey in value:
                        subval = value[subkey]
                        if subval is not None and not isinstance(
                            subval, (int, float)
                        ):
                            raise ResponseParseError(
                                f"Field '{field}.{subkey}' must be numeric, "
                                f"got {type(subval).__name__}."
                            )

        # Validate scenario objects
        for field in ("bullish_scenario", "base_scenario", "bearish_scenario"):
            value = report.get(field)
            if value is not None:
                if not isinstance(value, dict):
                    raise ResponseParseError(
                        f"Field '{field}' must be an object, "
                        f"got {type(value).__name__}."
                    )

        # If recommendation is no_trade, financial fields should be null
        if recommendation == "no_trade":
            financial_fields = [
                "entry_price", "stop_loss", "target_1", "target_2",
                "target_3", "quantity", "position_value",
                "risk_per_share", "reward_per_share",
            ]
            for field in financial_fields:
                if report.get(field) is not None:
                    report[field] = None

        return report

    @staticmethod
    def parse_and_validate_trade_report(
        raw_text: str,
    ) -> dict[str, Any]:
        """Parse raw AI response text and validate as a trade report.

        Args:
            raw_text: Raw text response from the AI model.

        Returns:
            A validated trade report dictionary.

        Raises:
            ResponseParseError: If parsing or validation fails.
        """
        parsed = ResponseParser.parse_json(raw_text)
        return ResponseParser.validate_trade_report(parsed)

    @staticmethod
    def parse_and_validate_market_analysis(
        raw_text: str,
    ) -> dict[str, Any]:
        """Parse raw AI response text and validate as a market analysis.

        Args:
            raw_text: Raw text response from the AI model.

        Returns:
            A validated market analysis dictionary.

        Raises:
            ResponseParseError: If parsing or validation fails.
        """
        parsed = ResponseParser.parse_json(raw_text)

        if not isinstance(parsed, dict):
            raise ResponseParseError(
                "Market analysis must be a JSON object, not "
                f"{type(parsed).__name__}."
            )

        # Validate market_regime if present
        regime = parsed.get("market_regime")
        if regime is not None:
            valid_regimes = {"bullish", "bearish", "sideways", "mixed"}
            if regime not in valid_regimes:
                raise ResponseParseError(
                    f"Invalid market_regime: {regime}. "
                    f"Must be one of {valid_regimes}."
                )

        return parsed

    @staticmethod
    def parse_and_validate_screening(
        raw_text: str,
    ) -> list[dict[str, Any]]:
        """Parse raw AI response text and validate as stock screening results.

        Args:
            raw_text: Raw text response from the AI model.

        Returns:
            A list of validated stock screening result dictionaries.

        Raises:
            ResponseParseError: If parsing or validation fails.
        """
        parsed = ResponseParser.parse_json(raw_text)

        if not isinstance(parsed, list):
            raise ResponseParseError(
                "Stock screening results must be a JSON array, not "
                f"{type(parsed).__name__}."
            )

        for item in parsed:
            if not isinstance(item, dict):
                raise ResponseParseError(
                    "Each screening result must be a JSON object."
                )
            if "symbol" not in item:
                raise ResponseParseError(
                    "Screening result missing 'symbol' field."
                )
            if "passed_screen" not in item:
                raise ResponseParseError(
                    "Screening result missing 'passed_screen' field."
                )

        return parsed

    @staticmethod
    def parse_and_validate_strategy_explanation(
        raw_text: str,
    ) -> dict[str, Any]:
        """Parse raw AI response text and validate as a strategy explanation.

        Args:
            raw_text: Raw text response from the AI model.

        Returns:
            A validated strategy explanation dictionary.

        Raises:
            ResponseParseError: If parsing or validation fails.
        """
        parsed = ResponseParser.parse_json(raw_text)

        if not isinstance(parsed, dict):
            raise ResponseParseError(
                "Strategy explanation must be a JSON object, not "
                f"{type(parsed).__name__}."
            )

        return parsed
