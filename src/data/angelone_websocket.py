"""Angel One SmartWebSocketV2 LTP streaming (read-only market data).

Wraps the installed ``SmartApi.smartWebSocketV2.SmartWebSocketV2`` SDK to
provide NSE cash-market LTP subscriptions over WebSocket.

No credentials, JWT tokens or feed tokens are logged. This module is
market-data only; it does not place or modify orders.
"""

from __future__ import annotations

import logging
import threading
import time
from datetime import datetime, timezone
from typing import Callable, Optional

from SmartApi.smartWebSocketV2 import SmartWebSocketV2


logger = logging.getLogger("stratiq.angelone_websocket")


# Angel One exchange type for NSE cash market (per SmartWebSocketV2 SDK).
NSE_CM_EXCHANGE_TYPE = 1

# LTP subscription mode (per SmartWebSocketV2 SDK).
LTP_MODE = 1

# Angel One represents LTP in the WebSocket binary feed in units where the
# actual price is obtained by dividing by 100 (documented SmartAPI scaling).
LTP_PRICE_DIVISOR = 100.0

# Default correlation id prefix for subscription requests.
CORRELATION_ID_PREFIX = "stratiq-live"


class AngelOneWebSocketError(Exception):
    """Raised for Angel One WebSocket operation failures."""


class AngelOneWebSocket:
    """Managed SmartWebSocketV2 LTP stream.

    Provides connect / subscribe / unsubscribe / close with an
    application-facing ``on_tick`` callback and thread-safe latest-tick
    cache access.
    """

    def __init__(
        self,
        auth_token: str,
        api_key: str,
        client_code: str,
        feed_token: str,
        on_tick: Optional[Callable[[dict], None]] = None,
        instrument_resolver: Optional[Callable[[str], Optional[dict]]] = None,
    ) -> None:
        """Initialize the WebSocket wrapper.

        Args:
            auth_token: JWT auth token from Angel One login.
            api_key: Angel One API key.
            client_code: Angel One client code.
            feed_token: Feed token from Angel One login.
            on_tick: Optional callback invoked with each normalized tick.
            instrument_resolver: Optional callable ``resolver(symbol) -> dict
                | None`` returning ``{"token": str, "exchangeType": int}``.
                Required to resolve symbols to instrument tokens.
        """

        if not all([auth_token, api_key, client_code, feed_token]):
            raise AngelOneWebSocketError(
                "auth_token, api_key, client_code and feed_token are required."
            )

        self._sdk = SmartWebSocketV2(
            auth_token=auth_token,
            api_key=api_key,
            client_code=client_code,
            feed_token=feed_token,
            max_retry_attempt=1,
            retry_strategy=0,
            retry_delay=10,
            retry_multiplier=2,
            retry_duration=60,
        )

        self._on_tick = on_tick
        self._instrument_resolver = instrument_resolver

        self._connect_thread: Optional[threading.Thread] = None
        self._connected = threading.Event()
        self._closed = threading.Event()
        self._lock = threading.RLock()

        self._subscribed_symbols: set[str] = set()
        self._subscribed_tokens: set[str] = set()
        self._symbol_to_token: dict[str, str] = {}
        self._symbol_to_exchange: dict[str, int] = {}
        self._token_to_symbols: dict[str, set[str]] = {}

        self.latest_ticks: dict[str, dict] = {}
        self._ticks_lock = threading.Lock()

        self._bind_callbacks()
        self._correlation_counter = 0
        self._counter_lock = threading.Lock()

    # ------------------------------------------------------------------ #
    # SDK callback binding
    # ------------------------------------------------------------------ #
    def _bind_callbacks(self) -> None:
        sdk = self._sdk
        sdk.on_open = self._on_open
        sdk.on_data = self._on_data
        sdk.on_close = self._on_close
        sdk.on_error = self._on_error
        sdk.on_control_message = self._on_control_message

    def _on_open(self, wsapp) -> None:
        self._connected.set()
        self._closed.clear()
        logger.info("Angel One WebSocket upstream connection opened.")

    def _on_data(self, wsapp, data: dict) -> None:
        try:
            tick = self._normalize_tick(data)
        except Exception:
            logger.warning("Failed to parse incoming WebSocket tick.")
            return

        token = tick.get("token")
        if not token:
            return

        # Resolve all symbols that reference this token (handles aliases).
        # Fall back to the token itself as the symbol key when no subscribed
        # symbol references it (e.g. an unsolicited tick).
        with self._lock:
            symbols = set(self._token_to_symbols.get(token, set()))

        if not symbols:
            symbols = {str(token)}

        primary_symbol = sorted(symbols)[0]
        tick["symbol"] = primary_symbol

        # Store the tick under every alias so each symbol can be read back.
        tick_copies = {}
        for symbol in symbols:
            copy = dict(tick)
            copy["symbol"] = symbol
            tick_copies[symbol] = copy

        with self._ticks_lock:
            self.latest_ticks.update(tick_copies)

        if self._on_tick is not None:
            for symbol in symbols:
                try:
                    self._on_tick(tick_copies[symbol])
                except Exception:
                    # Never let a user callback break the receive path.
                    logger.warning("User on_tick callback raised an exception.")

    def _on_close(self, wsapp) -> None:
        self._connected.clear()
        self._closed.set()
        logger.warning("Angel One WebSocket upstream connection closed.")

    def _on_error(self, *args, **kwargs) -> None:
        self._connected.clear()
        logger.error("Angel One WebSocket upstream connection error.")

    def _on_control_message(self, wsapp, message: dict) -> None:
        # Heartbeats and control messages are handled by the SDK internally.
        return None

    # ------------------------------------------------------------------ #
    # Tick normalization
    # ------------------------------------------------------------------ #
    @staticmethod
    def _normalize_tick(raw: dict) -> dict:
        """Normalize a raw SmartWebSocketV2 binary parse result.

        Returns a dict with symbol, exchange, token, last_traded_price,
        exchange_timestamp_ms, received_at and subscription_mode.
        """

        exchange_type = raw.get("exchange_type")
        token = raw.get("token")
        last_price_raw = raw.get("last_traded_price")
        exchange_timestamp_ms = raw.get("exchange_timestamp")

        if last_price_raw is None:
            last_price = None
        else:
            try:
                last_price = float(last_price_raw) / LTP_PRICE_DIVISOR
            except (TypeError, ValueError):
                last_price = None

        received_at = datetime.now(timezone.utc).isoformat()

        exchange_timestamp_iso = None
        if exchange_timestamp_ms is not None:
            try:
                exchange_timestamp_iso = (
                    datetime.fromtimestamp(
                        int(exchange_timestamp_ms) / 1000.0, tz=timezone.utc
                    ).isoformat()
                )
            except (TypeError, ValueError, OSError):
                exchange_timestamp_iso = None

        return {
            "symbol": str(token),  # resolved to real symbol by the caller
            "exchange": "NSE" if exchange_type == NSE_CM_EXCHANGE_TYPE else str(exchange_type),
            "token": str(token) if token is not None else None,
            "last_traded_price": last_price,
            "exchange_timestamp_ms": exchange_timestamp_ms,
            "exchange_timestamp_iso": exchange_timestamp_iso,
            "received_at": received_at,
            "subscription_mode": raw.get("subscription_mode_val") or "LTP",
        }

    # ------------------------------------------------------------------ #
    # Connection lifecycle
    # ------------------------------------------------------------------ #
    def connect(self, wait_timeout: float = 10.0) -> None:
        """Connect to the Angel One WebSocket feed.

        Runs the blocking SDK ``run_forever`` in a background daemon thread.
        Blocks until the connection is open or ``wait_timeout`` elapses.
        """

        with self._lock:
            if self._connect_thread is not None and self._connect_thread.is_alive():
                return

            self._closed.clear()
            self._connected.clear()

            def _run() -> None:
                try:
                    self._sdk.connect()
                except Exception:
                    self._connected.clear()
                    self._closed.set()

            self._connect_thread = threading.Thread(target=_run, daemon=True)
            self._connect_thread.start()

        if not self._connected.wait(timeout=wait_timeout):
            logger.error(
                "Angel One WebSocket upstream connection did not open "
                "within %s seconds.", wait_timeout
            )
            raise AngelOneWebSocketError(
                "WebSocket connection did not open within the timeout."
            )
        logger.info("Angel One WebSocket upstream connection established.")

    def close(self, wait_timeout: float = 5.0) -> None:
        """Close the WebSocket connection and stop the background thread."""

        self._closed.set()
        self._connected.clear()

        with self._lock:
            try:
                self._sdk.close_connection()
            except Exception:
                pass

            thread = self._connect_thread
            self._connect_thread = None

        if thread is not None and thread.is_alive():
            thread.join(timeout=wait_timeout)

        logger.info("Angel One WebSocket upstream connection closed cleanly.")

    def is_connected(self) -> bool:
        """Return True if the WebSocket is currently connected."""

        return self._connected.is_set() and not self._closed.is_set()

    # ------------------------------------------------------------------ #
    # Subscription management
    # ------------------------------------------------------------------ #
    def _next_correlation_id(self) -> str:
        with self._counter_lock:
            self._correlation_counter += 1
            return f"{CORRELATION_ID_PREFIX}-{self._correlation_counter}"

    def _resolve_symbol(self, symbol: str) -> Optional[tuple[str, int]]:
        """Resolve a single symbol to ``(token, exchange_type)``.

        Returns ``None`` if the symbol cannot be resolved or the resolver
        is not configured.
        """

        symbol = symbol.strip().upper()
        if not symbol:
            return None

        if self._instrument_resolver is None:
            return None

        info = self._instrument_resolver(symbol)
        if info is None:
            return None

        token = str(info.get("token"))
        exchange_type = int(
            info.get("exchangeType", NSE_CM_EXCHANGE_TYPE)
        )
        return token, exchange_type

    # ------------------------------------------------------------------ #
    # Subscription management
    # ------------------------------------------------------------------ #
    def subscribe(self, symbols: list[str]) -> list[str]:
        """Subscribe to LTP updates for the given symbols.

        Returns the list of symbols successfully subscribed (newly added).
        Symbols already subscribed or that cannot be resolved are skipped.

        Multiple symbols may resolve to the same instrument token (aliases).
        Each alias is tracked independently; the underlying token is only
        subscribed once.
        """

        if not symbols:
            return []

        if not self.is_connected():
            raise AngelOneWebSocketError(
                "WebSocket is not connected. Call connect() first."
            )

        # Phase 1: resolve and classify under the lock (read-only state peek
        # plus tentative alias bookkeeping for tokens already subscribed).
        alias_symbols: list[str] = []
        new_symbol_infos: list[tuple[str, str, int]] = []
        new_payloads_by_exchange: dict[int, list[str]] = {}
        newly_subscribed: list[str] = []
        tokens_being_added: set[str] = set()

        with self._lock:
            for symbol in symbols:
                symbol = symbol.strip().upper()
                if not symbol or symbol in self._subscribed_symbols:
                    continue

                resolved = self._resolve_symbol(symbol)
                if resolved is None:
                    continue

                token, exchange_type = resolved

                if token in self._token_to_symbols or token in tokens_being_added:
                    # Alias: token already subscribed (or being added this
                    # call), just track the symbol.
                    self._token_to_symbols.setdefault(token, set()).add(symbol)
                    self._symbol_to_token[symbol] = token
                    self._symbol_to_exchange[symbol] = exchange_type
                    self._subscribed_symbols.add(symbol)
                    alias_symbols.append(symbol)
                    newly_subscribed.append(symbol)
                else:
                    # New token: batch it for a single SDK subscribe call.
                    if exchange_type not in new_payloads_by_exchange:
                        new_payloads_by_exchange[exchange_type] = []
                    new_payloads_by_exchange[exchange_type].append(token)
                    tokens_being_added.add(token)
                    new_symbol_infos.append(
                        (symbol, token, exchange_type)
                    )
                    newly_subscribed.append(symbol)

            new_token_payloads = [
                {
                    "exchangeType": exchange_type,
                    "tokens": tokens,
                }
                for exchange_type, tokens in new_payloads_by_exchange.items()
            ]

        # Phase 2: SDK call outside the lock.
        if new_token_payloads:
            try:
                self._sdk.subscribe(
                    correlation_id=self._next_correlation_id(),
                    mode=LTP_MODE,
                    token_list=new_token_payloads,
                )
            except Exception as exc:
                raise AngelOneWebSocketError(
                    f"Failed to subscribe to symbols: {exc}"
                ) from exc

        # Phase 3: commit new-token state under the lock only after success.
        with self._lock:
            for symbol, token, exchange_type in new_symbol_infos:
                self._subscribed_symbols.add(symbol)
                self._subscribed_tokens.add(token)
                self._symbol_to_token[symbol] = token
                self._symbol_to_exchange[symbol] = exchange_type
                if token not in self._token_to_symbols:
                    self._token_to_symbols[token] = set()
                self._token_to_symbols[token].add(symbol)

        return newly_subscribed

    def unsubscribe(self, symbols: list[str]) -> list[str]:
        """Unsubscribe from LTP updates for the given symbols.

        Returns the list of symbols that were unsubscribed.

        A symbol is removed from the tracked set even if the underlying
        token remains subscribed because another alias still references it.
        The token is only unsubscribed from the feed when no subscribed
        symbol references it anymore.
        """

        if not symbols:
            return []

        # Phase 1: determine which symbols to remove and which tokens drop
        # to zero references. Read-only under the lock.
        normalized_symbols = [s.strip().upper() for s in symbols]
        symbols_to_remove_set = set()
        to_remove: list[str] = []
        tokens_to_unsubscribe_by_exchange: dict[int, list[str]] = {}
        tokens_marked_for_unsubscribe: set[str] = set()

        with self._lock:
            for symbol in normalized_symbols:
                if not symbol or symbol not in self._subscribed_symbols:
                    continue
                to_remove.append(symbol)
                symbols_to_remove_set.add(symbol)

            if not to_remove:
                return []

            for symbol in to_remove:
                token = self._symbol_to_token.get(symbol)
                if token is None or token in tokens_marked_for_unsubscribe:
                    continue
                exchange_type = self._symbol_to_exchange.get(
                    symbol, NSE_CM_EXCHANGE_TYPE
                )

                if token in self._token_to_symbols:
                    # Only unsubscribe the token if NO other subscribed
                    # symbol (including other aliases removed in this call)
                    # still references it.
                    remaining = self._token_to_symbols[token] - symbols_to_remove_set
                    if not remaining:
                        # Last alias for this token: unsubscribe from feed.
                        if exchange_type not in tokens_to_unsubscribe_by_exchange:
                            tokens_to_unsubscribe_by_exchange[exchange_type] = []
                        tokens_to_unsubscribe_by_exchange[exchange_type].append(
                            token
                        )
                        tokens_marked_for_unsubscribe.add(token)

        # Phase 2: SDK call outside the lock.
        if tokens_to_unsubscribe_by_exchange and self.is_connected():
            token_list = [
                {
                    "exchangeType": exchange_type,
                    "tokens": tokens,
                }
                for exchange_type, tokens in tokens_to_unsubscribe_by_exchange.items()
            ]
            try:
                self._sdk.unsubscribe(
                    correlation_id=self._next_correlation_id(),
                    mode=LTP_MODE,
                    token_list=token_list,
                )
            except Exception as exc:
                raise AngelOneWebSocketError(
                    f"Failed to unsubscribe from symbols: {exc}"
                ) from exc

        # Phase 3: commit state changes under the lock.
        with self._lock:
            for symbol in to_remove:
                token = self._symbol_to_token.pop(symbol, None)
                self._symbol_to_exchange.pop(symbol, None)
                self._subscribed_symbols.discard(symbol)
                self.latest_ticks.pop(symbol, None)

                if token is not None and token in self._token_to_symbols:
                    self._token_to_symbols[token].discard(symbol)
                    if not self._token_to_symbols[token]:
                        del self._token_to_symbols[token]
                        self._subscribed_tokens.discard(token)

        return to_remove

    def get_subscribed_symbols(self) -> list[str]:
        """Return the list of currently subscribed symbols."""

        with self._lock:
            return sorted(self._subscribed_symbols)

    def get_latest_tick(self, symbol: str) -> Optional[dict]:
        """Return the latest normalized tick for a symbol, or None."""

        symbol = symbol.strip().upper()
        with self._ticks_lock:
            tick = self.latest_ticks.get(symbol)
            return dict(tick) if tick is not None else None

    def get_all_latest_ticks(self) -> dict[str, dict]:
        """Return a copy of the latest normalized ticks for all symbols."""

        with self._ticks_lock:
            return {symbol: dict(tick) for symbol, tick in self.latest_ticks.items()}
