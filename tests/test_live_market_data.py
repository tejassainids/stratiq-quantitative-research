"""Mocked unit tests for the live market data layer.

Tests do not require live Angel One authentication, network access, or
order execution. The SmartWebSocketV2 SDK is fully mocked.
"""

from __future__ import annotations

import sys
import types
import time
from unittest import TestCase
from unittest.mock import MagicMock, patch

# --------------------------------------------------------------------------- #
# Stub out the SmartWebSocketV2 SDK before importing the modules under test
# so no real WebSocket connection is ever attempted.
# --------------------------------------------------------------------------- #

_smart_websocket_stub = types.ModuleType("SmartApi.smartWebSocketV2")


class _StubSmartWebSocketV2:
    """In-memory stub of SmartWebSocketV2 for testing."""

    SUBSCRIBE_ACTION = 1
    UNSUBSCRIBE_ACTION = 0
    LTP_MODE = 1
    NSE_CM = 1

    def __init__(self, auth_token, api_key, client_code, feed_token, **kwargs):
        self.auth_token = auth_token
        self.api_key = api_key
        self.client_code = client_code
        self.feed_token = feed_token
        self.on_open = None
        self.on_data = None
        self.on_close = None
        self.on_error = None
        self.on_control_message = None
        self.connect_called = False
        self.close_called = False
        self.subscriptions = []  # list of (correlation_id, mode, token_list)
        self.unsubscriptions = []
        self._connected = False
        self._close_raises = False
        self._connect_raises = False
        self._subscribe_raises = None
        self._unsubscribe_raises = None

    def connect(self):
        self.connect_called = True
        if self._connect_raises:
            raise self._connect_raises
        self._connected = True
        if self.on_open:
            self.on_open(None)

    def close_connection(self):
        self.close_called = True
        if self._close_raises:
            raise self._close_raises
        self._connected = False
        if self.on_close:
            self.on_close(None)

    def subscribe(self, correlation_id, mode, token_list):
        self.subscriptions.append((correlation_id, mode, token_list))
        if self._subscribe_raises:
            raise self._subscribe_raises

    def unsubscribe(self, correlation_id, mode, token_list):
        self.unsubscriptions.append((correlation_id, mode, token_list))
        if self._unsubscribe_raises:
            raise self._unsubscribe_raises

    @property
    def is_connected_stub(self):
        return self._connected


_smart_websocket_stub.SmartWebSocketV2 = _StubSmartWebSocketV2
sys.modules["SmartApi.smartWebSocketV2"] = _smart_websocket_stub

from src.data.angelone_websocket import (  # noqa: E402
    AngelOneWebSocket,
    AngelOneWebSocketError,
    LTP_PRICE_DIVISOR,
    NSE_CM_EXCHANGE_TYPE,
)
from src.data.live_market_service import (  # noqa: E402
    LiveMarketDataError,
    LiveMarketService,
)
from src.data.provider_factory import ProviderConfigurationError  # noqa: E402


def _make_provider_mock(jwt_token="jwt-token", feed_token="feed-token"):
    provider = MagicMock()
    provider.jwt_token = jwt_token
    provider.feed_token = feed_token
    provider.api_key = "api-key"
    provider.client_code = "client-code"
    provider.smart_api = MagicMock()

    instruments = {
        "RELIANCE": {"symbol": "RELIANCE-EQ", "token": "10626"},
        "TCS": {"symbol": "TCS-EQ", "token": "11536"},
        "INFY": {"symbol": "INFY-EQ", "token": "15944"},
    }

    def _get_instrument(symbol):
        symbol = symbol.strip().upper()
        if symbol.endswith("-EQ"):
            symbol = symbol[:-3]
        if symbol not in instruments:
            raise ValueError(f"NSE equity symbol not found: {symbol}")
        return instruments[symbol]

    provider._get_instrument = _get_instrument
    return provider


class TickNormalizationTests(TestCase):
    """Tick normalization and price conversion."""

    def test_price_conversion_divides_by_100(self):
        raw = {
            "subscription_mode": 1,
            "exchange_type": 1,
            "token": "10626",
            "sequence_number": 1,
            "exchange_timestamp": 1733400000000,
            "last_traded_price": 250050,  # 2500.50 after /100
        }
        tick = AngelOneWebSocket._normalize_tick(raw)
        self.assertAlmostEqual(tick["last_traded_price"], 2500.50)
        self.assertEqual(tick["token"], "10626")
        self.assertEqual(tick["exchange"], "NSE")
        self.assertIn("received_at", tick)
        self.assertEqual(tick["subscription_mode"], "LTP")

    def test_normalized_tick_structure(self):
        raw = {
            "subscription_mode": 1,
            "exchange_type": 1,
            "token": "11536",
            "last_traded_price": 350000,
        }
        tick = AngelOneWebSocket._normalize_tick(raw)
        expected_keys = {
            "symbol",
            "exchange",
            "token",
            "last_traded_price",
            "exchange_timestamp_ms",
            "exchange_timestamp_iso",
            "received_at",
            "subscription_mode",
        }
        self.assertEqual(set(tick.keys()), expected_keys)
        self.assertAlmostEqual(tick["last_traded_price"], 3500.00)

    def test_none_price_normalizes_to_none(self):
        raw = {
            "subscription_mode": 1,
            "exchange_type": 1,
            "token": "10626",
            "last_traded_price": None,
        }
        tick = AngelOneWebSocket._normalize_tick(raw)
        self.assertIsNone(tick["last_traded_price"])


class SubscriptionPayloadTests(TestCase):
    """Subscription payload generation."""

    def setUp(self):
        self.provider = _make_provider_mock()

    def _make_websocket(self, provider=None, **kwargs):
        if provider is None:
            provider = self.provider
        return AngelOneWebSocket(
            auth_token=provider.jwt_token,
            api_key=provider.api_key,
            client_code=provider.client_code,
            feed_token=provider.feed_token,
            instrument_resolver=lambda s: (
                provider._get_instrument(s) | {"exchangeType": 1}
                if s.strip().upper() in {"RELIANCE", "TCS", "INFY"}
                else None
            ),
            **kwargs,
        )

    def test_subscribe_builds_correct_token_list(self):
        ws = self._make_websocket()
        sdk = ws._sdk
        ws.connect()
        ws.subscribe(["RELIANCE", "TCS"])
        self.assertEqual(len(sdk.subscriptions), 1)
        corr_id, mode, token_list = sdk.subscriptions[0]
        self.assertEqual(mode, 1)
        self.assertEqual(token_list, [{"exchangeType": 1, "tokens": ["10626", "11536"]}])
        self.assertTrue(corr_id.startswith("stratiq-live-"))

    def test_subscribe_requires_connection(self):
        ws = self._make_websocket()
        with self.assertRaises(AngelOneWebSocketError):
            ws.subscribe(["RELIANCE"])

    def test_unsubscribe_removes_tokens(self):
        ws = self._make_websocket()
        sdk = ws._sdk
        ws.connect()
        ws.subscribe(["RELIANCE", "TCS"])
        ws.unsubscribe(["RELIANCE"])
        self.assertEqual(len(sdk.unsubscriptions), 1)
        corr_id, mode, token_list = sdk.unsubscriptions[0]
        self.assertEqual(mode, 1)
        self.assertEqual(token_list, [{"exchangeType": 1, "tokens": ["10626"]}])
        self.assertNotIn("RELIANCE", ws.get_subscribed_symbols())
        self.assertIn("TCS", ws.get_subscribed_symbols())

    def test_duplicate_subscribe_does_not_resubscribe(self):
        ws = self._make_websocket()
        sdk = ws._sdk
        ws.connect()
        ws.subscribe(["RELIANCE"])
        ws.subscribe(["RELIANCE"])
        # Only one subscribe request should have been sent.
        self.assertEqual(len(sdk.subscriptions), 1)
        self.assertEqual(ws.get_subscribed_symbols(), ["RELIANCE"])

    def test_unsubscribe_unknown_symbol_noop(self):
        ws = self._make_websocket()
        ws.connect()
        result = ws.unsubscribe(["UNKNOWN"])
        self.assertEqual(result, [])
        self.assertEqual(ws._sdk.unsubscriptions, [])


class LatestTickCacheTests(TestCase):
    """Latest-tick cache updates and access."""

    def setUp(self):
        self.provider = _make_provider_mock()
        self.received_ticks = []

    def _make_websocket(self):
        return AngelOneWebSocket(
            auth_token=self.provider.jwt_token,
            api_key=self.provider.api_key,
            client_code=self.provider.client_code,
            feed_token=self.provider.feed_token,
            on_tick=self.received_ticks.append,
            instrument_resolver=lambda s: (
                self.provider._get_instrument(s) | {"exchangeType": 1}
                if s.strip().upper() in {"RELIANCE", "TCS"}
                else None
            ),
        )

    def test_tick_cache_updated_on_data(self):
        ws = self._make_websocket()
        ws.connect()
        # Subscribe first so the token -> symbol mapping exists.
        ws.subscribe(["RELIANCE"])
        raw = {
            "subscription_mode": 1,
            "exchange_type": 1,
            "token": "10626",
            "last_traded_price": 250050,
            "exchange_timestamp": 1733400000000,
        }
        ws._on_data(None, raw)

        tick = ws.get_latest_tick("RELIANCE")
        self.assertIsNotNone(tick)
        self.assertAlmostEqual(tick["last_traded_price"], 2500.50)
        self.assertEqual(tick["token"], "10626")

        all_ticks = ws.get_all_latest_ticks()
        self.assertIn("RELIANCE", all_ticks)

    def test_on_tick_callback_invoked(self):
        ws = self._make_websocket()
        ws.connect()
        ws.subscribe(["TCS"])
        raw = {
            "subscription_mode": 1,
            "exchange_type": 1,
            "token": "11536",
            "last_traded_price": 350000,
        }
        ws._on_data(None, raw)
        self.assertEqual(len(self.received_ticks), 1)
        self.assertEqual(self.received_ticks[0]["token"], "11536")
        self.assertEqual(self.received_ticks[0]["symbol"], "TCS")


class AliasSubscriptionTests(TestCase):
    """Alias (multiple symbols per token) subscription handling."""

    def _make_resolver(self):
        """Resolver with an alias (RELIANCE & RELIANCE.EQ -> token 10626)
        and a different exchange type (GOLD -> exchange 5 / MCX)."""
        instruments = {
            "RELIANCE": {"token": "10626", "exchangeType": 1},
            "RELIANCE.EQ": {"token": "10626", "exchangeType": 1},
            "TCS": {"token": "11536", "exchangeType": 1},
            "GOLD": {"token": "234230", "exchangeType": 5},
        }

        def resolve(symbol):
            symbol = symbol.strip().upper()
            return instruments.get(symbol)

        return resolve

    def _make_websocket(self, resolver=None):
        if resolver is None:
            resolver = self._make_resolver()
        return AngelOneWebSocket(
            auth_token="jwt-token",
            api_key="api-key",
            client_code="client-code",
            feed_token="feed-token",
            instrument_resolver=resolver,
        )

    def test_alias_subscription_single_sdk_call(self):
        """Two symbols mapping to the same token produce one SDK subscribe."""
        ws = self._make_websocket()
        sdk = ws._sdk
        ws.connect()
        result = ws.subscribe(["RELIANCE", "RELIANCE.EQ"])
        self.assertEqual(sorted(result), ["RELIANCE", "RELIANCE.EQ"])
        # Only one subscribe request, with one token.
        self.assertEqual(len(sdk.subscriptions), 1)
        corr_id, mode, token_list = sdk.subscriptions[0]
        self.assertEqual(mode, 1)
        self.assertEqual(
            token_list, [{"exchangeType": 1, "tokens": ["10626"]}]
        )
        # Both symbols tracked; token has two symbol aliases.
        self.assertEqual(sorted(ws.get_subscribed_symbols()), ["RELIANCE", "RELIANCE.EQ"])
        self.assertEqual(len(ws._token_to_symbols["10626"]), 2)

    def test_partial_alias_unsubscribe_keeps_token(self):
        """Unsubscribing one alias keeps the token subscribed via the other."""
        ws = self._make_websocket()
        sdk = ws._sdk
        ws.connect()
        ws.subscribe(["RELIANCE", "RELIANCE.EQ"])
        sdk.subscriptions.clear()  # reset after initial subscribe

        result = ws.unsubscribe(["RELIANCE"])
        self.assertEqual(result, ["RELIANCE"])
        self.assertIn("RELIANCE.EQ", ws.get_subscribed_symbols())
        self.assertNotIn("RELIANCE", ws.get_subscribed_symbols())
        # Token still referenced, so no SDK unsubscribe should fire.
        self.assertEqual(sdk.unsubscriptions, [])
        self.assertIn("10626", ws._subscribed_tokens)
        self.assertEqual(len(ws._token_to_symbols["10626"]), 1)

    def test_final_alias_unsubscribe_removes_token(self):
        """Unsubscribing the last alias removes the token from the feed."""
        ws = self._make_websocket()
        sdk = ws._sdk
        ws.connect()
        ws.subscribe(["RELIANCE", "RELIANCE.EQ"])
        sdk.subscriptions.clear()
        sdk.unsubscriptions.clear()

        result = ws.unsubscribe(["RELIANCE", "RELIANCE.EQ"])
        self.assertEqual(sorted(result), ["RELIANCE", "RELIANCE.EQ"])
        self.assertEqual(ws.get_subscribed_symbols(), [])
        # Token dropped to zero refs: SDK unsubscribe fired.
        self.assertEqual(len(sdk.unsubscriptions), 1)
        corr_id, mode, token_list = sdk.unsubscriptions[0]
        self.assertEqual(mode, 1)
        self.assertEqual(
            token_list, [{"exchangeType": 1, "tokens": ["10626"]}]
        )
        self.assertNotIn("10626", ws._subscribed_tokens)
        self.assertNotIn("10626", ws._token_to_symbols)

    def test_unsubscribe_groups_by_exchange_type(self):
        """Unsubscribe payload groups tokens by their actual exchange type."""
        ws = self._make_websocket()
        sdk = ws._sdk
        ws.connect()
        ws.subscribe(["RELIANCE", "GOLD"])
        sdk.subscriptions.clear()
        sdk.unsubscriptions.clear()

        result = ws.unsubscribe(["RELIANCE", "GOLD"])
        self.assertEqual(sorted(result), ["GOLD", "RELIANCE"])
        # One SDK unsubscribe call, token_list grouped by exchange type.
        self.assertEqual(len(sdk.unsubscriptions), 1)
        corr_id, mode, token_list = sdk.unsubscriptions[0]
        self.assertEqual(mode, 1)
        self.assertEqual(
            sorted(token_list, key=lambda x: x["exchangeType"]),
            [
                {"exchangeType": 1, "tokens": ["10626"]},
                {"exchangeType": 5, "tokens": ["234230"]},
            ],
        )


class ConnectionErrorTests(TestCase):
    """Connection error handling and safe shutdown."""

    def setUp(self):
        self.provider = _make_provider_mock()

    def test_connect_failure_raises_useful_error(self):
        ws = AngelOneWebSocket(
            auth_token=self.provider.jwt_token,
            api_key=self.provider.api_key,
            client_code=self.provider.client_code,
            feed_token=self.provider.feed_token,
            instrument_resolver=lambda s: {"token": "10626", "exchangeType": 1},
        )
        ws._sdk._connect_raises = RuntimeError("network down")
        with self.assertRaises(AngelOneWebSocketError):
            ws.connect(wait_timeout=1)

    def test_close_stops_stream(self):
        ws = AngelOneWebSocket(
            auth_token=self.provider.jwt_token,
            api_key=self.provider.api_key,
            client_code=self.provider.client_code,
            feed_token=self.provider.feed_token,
            instrument_resolver=lambda s: {"token": "10626", "exchangeType": 1},
        )
        ws.connect()
        ws.close()
        self.assertTrue(ws._sdk.close_called)
        self.assertFalse(ws.is_connected())

    def test_missing_tokens_raises(self):
        with self.assertRaises(AngelOneWebSocketError):
            AngelOneWebSocket(
                auth_token="",
                api_key="api-key",
                client_code="client-code",
                feed_token="feed-token",
                instrument_resolver=lambda s: {"token": "10626", "exchangeType": 1},
            )


class LiveMarketServiceTests(TestCase):
    """Application-facing live market data service."""

    def setUp(self):
        self.provider = _make_provider_mock()

    @patch("src.data.live_market_service.AngelOneWebSocket")
    def test_get_ltp_uses_provider(self, mock_ws_class):
        service = LiveMarketService(data_provider=self.provider)
        self.provider.smart_api.ltpData.return_value = {
            "status": True,
            "data": {"ltp": "2500.50", "timestamp": "2026-01-01 10:00:00"},
        }
        quote = service.get_ltp("RELIANCE")
        self.assertAlmostEqual(quote["last_traded_price"], 2500.50)
        self.assertEqual(quote["symbol"], "RELIANCE")
        self.provider.smart_api.ltpData.assert_called_once_with(
            "NSE", "RELIANCE-EQ", "10626"
        )

    @patch("src.data.live_market_service.AngelOneWebSocket")
    def test_get_ltp_unknown_symbol_raises(self, mock_ws_class):
        service = LiveMarketService(data_provider=self.provider)
        with self.assertRaises(LiveMarketDataError):
            service.get_ltp("UNKNOWN_SYMBOL")

    @patch("src.data.live_market_service.AngelOneWebSocket")
    def test_get_quotes_batch(self, mock_ws_class):
        service = LiveMarketService(data_provider=self.provider)
        self.provider.get_quotes.return_value = {
            "RELIANCE": {
                "symbol": "RELIANCE",
                "exchange": "NSE",
                "token": "10626",
                "last_traded_price": 2500.50,
                "timestamp": None,
            }
        }
        quotes = service.get_quotes(["RELIANCE"])
        self.assertIn("RELIANCE", quotes)
        self.provider.get_quotes.assert_called_once_with(["RELIANCE"])

    @patch("src.data.live_market_service.AngelOneWebSocket")
    def test_subscribe_unsubscribe_flow(self, mock_ws_class):
        mock_ws = MagicMock()
        mock_ws.is_connected.return_value = True
        mock_ws.subscribe.return_value = ["RELIANCE", "TCS"]
        mock_ws.unsubscribe.return_value = ["RELIANCE"]
        mock_ws_class.return_value = mock_ws

        service = LiveMarketService(data_provider=self.provider)
        result = service.subscribe(["RELIANCE", "TCS"])
        self.assertEqual(result, ["RELIANCE", "TCS"])
        mock_ws.subscribe.assert_called_once_with(["RELIANCE", "TCS"])

        result = service.unsubscribe(["RELIANCE"])
        self.assertEqual(result, ["RELIANCE"])
        mock_ws.unsubscribe.assert_called_once_with(["RELIANCE"])

    @patch("src.data.live_market_service.AngelOneWebSocket")
    def test_latest_tick_cache_delegation(self, mock_ws_class):
        mock_ws = MagicMock()
        mock_ws.get_latest_tick.return_value = {
            "symbol": "RELIANCE",
            "last_traded_price": 2500.50,
        }
        mock_ws.get_all_latest_ticks.return_value = {}
        mock_ws.get_subscribed_symbols.return_value = ["RELIANCE"]
        mock_ws.is_connected.return_value = True
        mock_ws_class.return_value = mock_ws

        service = LiveMarketService(data_provider=self.provider)
        service._websocket = mock_ws  # Simulate a started stream.
        tick = service.get_latest_tick("RELIANCE")
        self.assertEqual(tick["last_traded_price"], 2500.50)
        mock_ws.get_latest_tick.assert_called_once_with("RELIANCE")

        self.assertEqual(service.get_all_latest_ticks(), {})
        self.assertEqual(service.get_subscribed_symbols(), ["RELIANCE"])
        self.assertTrue(service.is_streaming())

    @patch("src.data.live_market_service.AngelOneWebSocket")
    def test_stop_stream_closes_websocket(self, mock_ws_class):
        mock_ws = MagicMock()
        mock_ws.is_connected.return_value = True
        mock_ws_class.return_value = mock_ws

        service = LiveMarketService(data_provider=self.provider)
        service._websocket = mock_ws  # Simulate a started stream.
        service.stop_stream()
        mock_ws.close.assert_called_once()

    def test_requires_angelone_provider(self):
        yahoo = object()  # Lacks jwt_token, feed_token, get_quotes, etc.
        with self.assertRaises(LiveMarketDataError):
            LiveMarketService(data_provider=yahoo)

    def test_get_quotes_empty_raises(self):
        service = LiveMarketService(data_provider=self.provider)
        self.provider.get_quotes = MagicMock(
            side_effect=ValueError("At least one symbol is required.")
        )
        with self.assertRaises(ValueError):
            service.get_quotes([])


if __name__ == "__main__":
    import unittest
    unittest.main()
