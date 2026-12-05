"""Market data provider factory.

Constructs a selectable market-data provider based on the
``MARKET_DATA_PROVIDER`` environment variable (default: ``ANGELONE``).

Supported providers:
    ANGELONE - Angel One SmartAPI (NSE equity, read-only market data)
    YAHOO    - Yahoo Finance

Credentials are read only from environment variables / ``.env``. They are
never hardcoded or printed here.
"""

import os
from typing import Optional

from dotenv import load_dotenv

from src.data.base import BaseDataProvider
from src.data.yahoo_provider import YahooFinanceProvider

ENV_VAR = "MARKET_DATA_PROVIDER"
DEFAULT_PROVIDER = "ANGELONE"

SUPPORTED_PROVIDERS = ("ANGELONE", "YAHOO")

ANGELONE_CREDENTIAL_VARS = (
    "ANGELONE_API_KEY",
    "ANGELONE_CLIENT_CODE",
    "ANGELONE_PIN",
    "ANGELONE_TOTP_SECRET",
)


class ProviderConfigurationError(Exception):
    """Raised when a market data provider cannot be constructed."""


def get_provider_name() -> str:
    """Return the provider name configured via the environment variable.

    Defaults to :data:`DEFAULT_PROVIDER` (``ANGELONE``) when the variable
    is unset or empty.
    """

    name = os.getenv(ENV_VAR, DEFAULT_PROVIDER)
    if not name or not name.strip():
        return DEFAULT_PROVIDER
    return name.strip().upper()


def _normalize_provider_name(provider_name: str) -> str:
    """Normalize an explicitly supplied provider name.

    Rejects empty or whitespace-only names with a useful error.
    """

    if not provider_name or not provider_name.strip():
        raise ProviderConfigurationError(
            "Provider name must not be empty. "
            f"Supported providers: {SUPPORTED_PROVIDERS}. "
            f"Set the {ENV_VAR} environment variable or supply an explicit "
            "provider name."
        )

    return provider_name.strip().upper()


def create_provider(provider_name: Optional[str] = None) -> BaseDataProvider:
    """Build and return the requested market data provider.

    Args:
        provider_name: Explicit provider name (``ANGELONE`` or ``YAHOO``).
            When omitted (``None``), the value of the
            ``MARKET_DATA_PROVIDER`` environment variable is used,
            defaulting to ``ANGELONE``. An explicitly supplied empty or
            whitespace-only name is rejected.

    Returns:
        An instance of a :class:`BaseDataProvider` subclass.

    Raises:
        ProviderConfigurationError: If the provider name is unsupported,
            empty, or the Angel One credentials are missing from the
            environment.
    """

    if provider_name is None:
        name = get_provider_name()
    else:
        name = _normalize_provider_name(provider_name)

    if name not in SUPPORTED_PROVIDERS:
        raise ProviderConfigurationError(
            f"Unsupported market data provider: {name!r}. "
            f"Supported providers: {SUPPORTED_PROVIDERS}. "
            f"Set the {ENV_VAR} environment variable to one of "
            f"{SUPPORTED_PROVIDERS}."
        )

    if name == "YAHOO":
        return YahooFinanceProvider()

    # ANGELONE: lazy import so selecting YAHOO does not require the Angel
    # One SDK. Credentials come from environment / .env only.
    from src.data.angelone_provider import AngelOneProvider  # noqa: PLC0415

    load_dotenv()  # Idempotent; does not override existing env vars.

    missing = [
        variable
        for variable in ANGELONE_CREDENTIAL_VARS
        if not os.getenv(variable)
    ]

    if missing:
        raise ProviderConfigurationError(
            "Missing Angel One credentials in environment/.env: "
            + ", ".join(missing)
            + ". Set them (or select YAHOO via the "
            + ENV_VAR
            + " environment variable) before using the ANGELONE provider."
        )

    return AngelOneProvider()
