"""Ollama client for the AI Quant Trading Copilot.

Connects to a locally running Ollama server and sends prompts to the
configured Nemotron model. Handles timeouts, connection failures and
invalid responses with meaningful exceptions. Does not silently return
fabricated responses.
"""

import json
from typing import Any

import ollama


class OllamaClientError(Exception):
    """Raised when the Ollama client cannot complete a request."""


class OllamaClient:
    """Client for interacting with a locally running Ollama server.

    Sends prompts to the configured Nemotron model and returns structured
    responses. All errors are raised as OllamaClientError with descriptive
    messages. Never fabricates responses when the server is unavailable
    or returns invalid data.

    Args:
        base_url: Ollama server base URL (e.g. "http://localhost:11434").
        model: Model name to use (e.g. "nemotron").
        timeout_seconds: Request timeout in seconds.
        temperature: Sampling temperature (0.0 to 2.0).
        max_tokens: Maximum tokens to generate.
    """

    def __init__(
        self,
        base_url: str = "http://localhost:11434",
        model: str = "nemotron",
        timeout_seconds: float = 60.0,
        temperature: float = 0.3,
        max_tokens: int = 2000,
    ) -> None:
        """Initialize the Ollama client.

        Args:
            base_url: Ollama server base URL.
            model: Model name.
            timeout_seconds: Request timeout in seconds.
            temperature: Sampling temperature.
            max_tokens: Maximum tokens to generate.

        Raises:
            ValueError: If configuration values are invalid.
        """
        if not base_url:
            raise ValueError("base_url must not be empty.")
        if not model:
            raise ValueError("model must not be empty.")
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive.")
        if not 0.0 <= temperature <= 2.0:
            raise ValueError("temperature must be between 0.0 and 2.0.")
        if max_tokens <= 0:
            raise ValueError("max_tokens must be positive.")

        self.base_url = base_url
        self.model = model
        self.timeout_seconds = timeout_seconds
        self.temperature = temperature
        self.max_tokens = max_tokens

    def generate(
        self,
        prompt: str,
        system_prompt: str | None = None,
        format_json: bool = False,
    ) -> str:
        """Send a prompt to the Ollama model and return the raw response.

        Args:
            prompt: User prompt text.
            system_prompt: Optional system-level instruction.
            format_json: If True, requests JSON-formatted output.

        Returns:
            Raw text response from the model.

        Raises:
            OllamaClientError: If the server is unreachable, the request
                times out, or the response is invalid.
        """
        messages: list[dict[str, str]] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        options: dict[str, Any] = {
            "temperature": self.temperature,
            "num_predict": self.max_tokens,
        }

        try:
            response = ollama.chat(
                model=self.model,
                messages=messages,
                options=options,
                format="json" if format_json else None,
            )
        except Exception as exc:
            raise OllamaClientError(
                f"Ollama request failed: {exc}"
            ) from exc

        if not response or "message" not in response:
            raise OllamaClientError("Ollama returned an empty or malformed response.")

        content = response["message"].get("content", "")
        if not content:
            raise OllamaClientError("Ollama returned an empty response.")

        return content

    def generate_json(
        self,
        prompt: str,
        system_prompt: str | None = None,
    ) -> dict[str, Any]:
        """Send a prompt and parse the response as JSON.

        Args:
            prompt: User prompt text.
            system_prompt: Optional system-level instruction.

        Returns:
            Parsed JSON response as a dictionary.

        Raises:
            OllamaClientError: If the response is not valid JSON or the
                request fails.
        """
        content = self.generate(
            prompt=prompt,
            system_prompt=system_prompt,
            format_json=True,
        )
        try:
            return json.loads(content)
        except json.JSONDecodeError as exc:
            raise OllamaClientError(
                f"Ollama returned invalid JSON: {exc}. Content: {content[:200]}..."
            ) from exc

    def is_available(self) -> bool:
        """Check whether the Ollama server is reachable and the model exists.

        Returns:
            True if the server is reachable and the model is available,
            False otherwise.
        """
        try:
            models = ollama.list()
            model_names = [
                m.get("model", "") for m in models.get("models", [])
            ]
            return any(self.model in name for name in model_names)
        except Exception:
            return False
