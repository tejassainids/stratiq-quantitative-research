"""Reusable live market data service for Angel One (read-only).

Provides an application-facing interface for:
- Single-symbol and batch REST LTP quotes.
- WebSocket LTP streaming with a thread-safe latest-tick cache.
- Subscribe / unsubscribe / start / stop lifecycle.

Market data only. No order execution. Not coupled to the frontend.
"""

from __future__ import annotations

import logging
import threading
from typing import Callable, Optional

from src.data.angelone_websocket import AngelOneWebSocket
from src.data.provider_factory import create_provider


logger = logging.getLogger("stratiq.live_market_service")


class LiveMarketDataError(Exception):
    """Raised for live market data service failures."""


class LiveMarketService:
    """Application-facing live market data service.

    Wraps an Angel One provider (REST quotes) and an Angel One WebSocket
    (LTP stream) behind a single thread-safe interface.
    """

    def __init__(
        self,
        data_provider: Optional[AngelOneProvider] = None,
        on_tick: Optional[Callable[[dict], None]] = None,
    ) -> None:
        """Initialize the live market data service.

        Args:
            data_provider: Optional Angel One provider instance. When not
                supplied, the default provider from the factory is used
                (Angel One by default via ``MARKET_DATA_PROVIDER``).
            on_tick: Optional callback invoked with every normalized tick
                received over the WebSocket stream.
        """

        if data_provider is None:
            data_provider = create_provider()

        required_attrs = (
            "jwt_token",
            "feed_token",
            "api_key",
            "client_code",
            "smart_api",
            "_get_instrument",
            "get_quotes",
        )
        missing = [attr for attr in required_attrs if not hasattr(data_provider, attr)]
        if missing:
            raise LiveMarketDataError(
                "LiveMarketService requires an Angel One provider with "
                f"session tokens: {', '.join(missing)}. "
                "Yahoo Finance does not support live LTP quotes."
            )

        self._provider = data_provider
        self._on_tick = on_tick

        self._websocket: Optional[AngelOneWebSocket] = None
        self._ws_lock = threading.Lock()
        self._started = False

    # ------------------------------------------------------------------ #
    # REST quotes
    # ------------------------------------------------------------------ #
    def get_ltp(self, symbol: str) -> dict:
        """Return the latest traded price for a single symbol.

        Returns a normalized dict:
        {"symbol", "exchange", "token", "last_traded_price", "timestamp"}.
        """

        symbol = symbol.strip().upper()
        try:
            instrument = self._provider._get_instrument(symbol)
        except ValueError as exc:
            raise LiveMarketDataError(f"Unknown symbol: {symbol}") from exc

        if self._provider.smart_api is None:
            raise LiveMarketDataError("Angel One session is not authenticated.")

        response = self._provider.smart_api.ltpData(
            "NSE",
            instrument["symbol"],
            instrument["token"],
        )

        if not response or response.get("status") is not True:
            message = (
                response.get("message", "Unknown LTP error")
                if response else "Empty LTP response"
            )
            raise LiveMarketDataError(f"Angel One LTP failed: {message}")

        data = response.get("data") or {}
        last_price = data.get("ltp")

        try:
            last_price = float(last_price)
        except (TypeError, ValueError) as exc:
            raise LiveMarketDataError(
                f"Invalid LTP value for {symbol}: {last_price}"
            ) from exc

        return {
            "symbol": symbol,
            "exchange": "NSE",
            "token": instrument["token"],
            "last_traded_price": last_price,
            "timestamp": data.get("timestamp"),
        }

    def get_quotes(self, symbols: list[str]) -> dict[str, dict]:
        """Return live LTP quotes for multiple symbols (batch REST request).

        See :meth:`AngelOneProvider.get_quotes` for details and limits.
        """

        return self._provider.get_quotes(symbols)

    # ------------------------------------------------------------------ #
    # WebSocket stream
    # ------------------------------------------------------------------ #
    def _build_websocket(self) -> AngelOneWebSocket:
        provider = self._provider

        def _resolve_symbol(symbol: str) -> Optional[dict]:
            try:
                instrument = provider._get_instrument(symbol)
            except ValueError:
                return None
            return {
                "token": instrument["token"],
                "exchangeType": 1,  # NSE_CM per SmartWebSocketV2 SDK
            }

        return AngelOneWebSocket(
            auth_token=provider.jwt_token,
            api_key=provider.api_key,
            client_code=provider.client_code,
            feed_token=provider.feed_token,
            on_tick=self._on_tick,
            instrument_resolver=_resolve_symbol,
        )

    def start_stream(self, wait_timeout: float = 30.0) -> None:
        """Connect to the Angel One WebSocket LTP feed.

        Args:
            wait_timeout: Maximum seconds to wait for the upstream WebSocket
                to open. Increased for production networks (Render, etc.)
                where SSL handshake and Angel One handshake may take longer.
        """

        with self._ws_lock:
            if self._started and self._websocket is not None:
                if self._websocket.is_connected():
                    logger.debug(
                        "Live stream already connected; skipping reconnect."
                    )
                    return
                self._stop_stream_locked()

            self._websocket = self._build_websocket()

        try:
            self._websocket.connect(wait_timeout=wait_timeout)
        except Exception:
            with self._ws_lock:
                self._websocket = None
            logger.warning(
                "Live market stream failed to connect within %s seconds. "
                "Check Angel One credentials and network connectivity.",
                wait_timeout,
            )
            raise

        self._started = True
        logger.info(
            "Live market stream connected to Angel One WebSocket feed."
        )

    def subscribe(self, symbols: list[str]) -> list[str]:
        """Subscribe to live LTP updates for the given symbols.

        Automatically starts the stream if it is not running.
        """

        if not symbols:
            return []

        with self._ws_lock:
            if self._websocket is None or not self._websocket.is_connected():
                self._start_stream_locked(wait_timeout=30.0)
            websocket = self._websocket

        return websocket.subscribe(symbols)

    def _start_stream_locked(self, wait_timeout: float = 30.0) -> None:
        """Start the stream assuming the websocket lock is held."""

        if self._websocket is not None and self._websocket.is_connected():
            return

        self._websocket = self._build_websocket()
        self._websocket.connect(wait_timeout=wait_timeout)
        self._started = True

    def _stop_stream_locked(self) -> None:
        """Stop the stream assuming the websocket lock is held."""

        if self._websocket is not None:
            try:
                self._websocket.close()
            except Exception:
                pass
            self._websocket = None
        self._started = False
        logger.info("Live market stream stopped.")

    def unsubscribe(self, symbols: list[str]) -> list[str]:
        """Unsubscribe from live LTP updates for the given symbols."""

        if not symbols:
            return []

        with self._ws_lock:
            websocket = self._websocket

        if websocket is None:
            return []

        return websocket.unsubscribe(symbols)

    def get_latest_tick(self, symbol: str) -> Optional[dict]:
        """Return the latest normalized tick for a symbol, or None."""

        with self._ws_lock:
            websocket = self._websocket

        if websocket is None:
            return None

        return websocket.get_latest_tick(symbol)

    def get_all_latest_ticks(self) -> dict[str, dict]:
        """Return a copy of the latest normalized ticks for all symbols."""

        with self._ws_lock:
            websocket = self._websocket

        if websocket is None:
            return {}

        return websocket.get_all_latest_ticks()

    def get_subscribed_symbols(self) -> list[str]:
        """Return the list of currently subscribed symbols."""

        with self._ws_lock:
            websocket = self._websocket

        if websocket is None:
            return []

        return websocket.get_subscribed_symbols()

    def is_streaming(self) -> bool:
        """Return True if the WebSocket stream is connected."""

        with self._ws_lock:
            websocket = self._websocket

        if websocket is None:
            return False

        return websocket.is_connected()

    def stop_stream(self) -> None:
        """Stop the WebSocket stream safely."""

        with self._ws_lock:
            self._stop_stream_locked()
            self._started = False
