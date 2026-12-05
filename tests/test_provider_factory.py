"""Focused tests for the market data provider factory.

These tests mock credentials and provider construction so they never
require live Angel One authentication or network access.
"""

import os
import sys
from unittest import TestCase
from unittest.mock import patch

from src.data.provider_factory import (
    DEFAULT_PROVIDER,
    ENV_VAR,
    ProviderConfigurationError,
    create_provider,
    get_provider_name,
)


class ProviderFactoryTests(TestCase):
    """Selection and validation behaviour of create_provider."""

    def _env(self, **overrides):
        """Return a hermetic environment dict for patching."""
        env = {}
        env.update(overrides)
        return env

    def _clear_angelone_module(self):
        """Remove the Angel One module from sys.modules if present."""
        sys.modules.pop("src.data.angelone_provider", None)

    def test_yahoo_provider_selected_via_env(self):
        env = self._env(**{ENV_VAR: "YAHOO"})
        with patch.dict(os.environ, env, clear=True):
            with patch(
                "src.data.provider_factory.YahooFinanceProvider"
            ) as mock_provider:
                provider = create_provider()
                mock_provider.assert_called_once_with()
                self.assertIs(provider, mock_provider.return_value)

    def test_yahoo_selection_does_not_import_angelone_sdk(self):
        """Selecting YAHOO must not import the Angel One SDK."""
        self._clear_angelone_module()
        env = self._env(**{ENV_VAR: "YAHOO"})
        with patch.dict(os.environ, env, clear=True):
            with patch("src.data.provider_factory.YahooFinanceProvider"):
                create_provider()
        self.assertNotIn("src.data.angelone_provider", sys.modules)

    def test_angelone_is_default_when_env_unset(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(get_provider_name(), DEFAULT_PROVIDER)
            self.assertEqual(get_provider_name(), "ANGELONE")

    def test_angelone_explicit_selection(self):
        creds = {
            "ANGELONE_API_KEY": "test_key",
            "ANGELONE_CLIENT_CODE": "test_client",
            "ANGELONE_PIN": "test_pin",
            "ANGELONE_TOTP_SECRET": "test_secret",
            ENV_VAR: "ANGELONE",
        }
        with patch.dict(os.environ, creds, clear=True):
            with patch(
                "src.data.provider_factory.load_dotenv", return_value=None
            ), patch(
                "src.data.angelone_provider.AngelOneProvider"
            ) as mock_provider:
                provider = create_provider()
                mock_provider.assert_called_once_with()
                self.assertIs(provider, mock_provider.return_value)

    def test_explicit_provider_name_overrides_env(self):
        creds = {
            "ANGELONE_API_KEY": "test_key",
            "ANGELONE_CLIENT_CODE": "test_client",
            "ANGELONE_PIN": "test_pin",
            "ANGELONE_TOTP_SECRET": "test_secret",
        }
        env = self._env(**{**creds, ENV_VAR: "YAHOO"})
        with patch.dict(os.environ, env, clear=True):
            with patch(
                "src.data.angelone_provider.AngelOneProvider"
            ) as mock_provider:
                provider = create_provider("ANGELONE")
                mock_provider.assert_called_once_with()
                self.assertIs(provider, mock_provider.return_value)

    def test_explicit_empty_provider_name_raises(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(ProviderConfigurationError) as ctx:
                create_provider("")
        message = str(ctx.exception)
        self.assertIn("Provider name must not be empty", message)

    def test_explicit_whitespace_provider_name_raises(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(ProviderConfigurationError) as ctx:
                create_provider("   ")
        message = str(ctx.exception)
        self.assertIn("Provider name must not be empty", message)

    def test_unsupported_provider_raises(self):
        with patch.dict(os.environ, {ENV_VAR: "BROKER"}, clear=True):
            with self.assertRaises(ProviderConfigurationError) as ctx:
                create_provider()
        self.assertIn("Unsupported market data provider", str(ctx.exception))
        self.assertIn("BROKER", str(ctx.exception))
        self.assertIn(ENV_VAR, str(ctx.exception))

    def test_explicit_unsupported_provider_raises(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(ProviderConfigurationError) as ctx:
                create_provider("BROKER")
        self.assertIn("Unsupported market data provider", str(ctx.exception))
        self.assertIn("BROKER", str(ctx.exception))

    def test_missing_angelone_credentials_raises(self):
        env = self._env(**{ENV_VAR: "ANGELONE"})
        with patch.dict(os.environ, env, clear=True):
            with patch(
                "src.data.provider_factory.load_dotenv", return_value=None
            ):
                with self.assertRaises(
                    ProviderConfigurationError
                ) as ctx:
                    create_provider()
        message = str(ctx.exception)
        self.assertIn("Missing Angel One credentials", message)
        self.assertIn("ANGELONE_API_KEY", message)
        self.assertIn(".env", message)

    def test_provider_classes_implement_base_interface(self):
        from src.data.base import BaseDataProvider
        from src.data.angelone_provider import AngelOneProvider
        from src.data.yahoo_provider import YahooFinanceProvider

        self.assertTrue(issubclass(YahooFinanceProvider, BaseDataProvider))
        self.assertTrue(issubclass(AngelOneProvider, BaseDataProvider))
