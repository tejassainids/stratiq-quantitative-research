"""Live market data REST and WebSocket API routes.

Provides:
- REST endpoints for single/batch LTP quotes and feed status
- A WebSocket endpoint for streaming LTP ticks to frontend clients

Market data only. No order execution. Angel One credentials are read
exclusively from backend environment variables and are never exposed
to the frontend.
"""

import asyncio
import json
import logging
from typing import Any, Optional

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool

from src.data.live_market_service import LiveMarketService, LiveMarketDataError
from src.data.angelone_provider import AngelOneProvider

from backend.app.schemas.live_market import (
    SymbolRequest,
    SymbolsRequest,
    QuoteResponse,
    FeedStatusResponse,
    SubscribeRequest,
    TickMessage,
    StatusMessage,
    ErrorMessage,
)

logger = logging.getLogger("stratiq.live_market")

router = APIRouter(prefix="/live-market", tags=["Live Market Data"])

# --------------------------------------------------------------------------- #
# Module-level service singleton
# --------------------------------------------------------------------------- #

_live_market_service: Optional[LiveMarketService] = None


def get_live_market_service() -> LiveMarketService:
    """Return the initialized LiveMarketService singleton."""

    if _live_market_service is None:
        raise HTTPException(
            status_code=503,
            detail="Live market service is not initialized.",
        )
    return _live_market_service


def set_live_market_service(service: LiveMarketService) -> None:
    """Set the LiveMarketService singleton (used by FastAPI lifespan)."""

    global _live_market_service
    _live_market_service = service


# --------------------------------------------------------------------------- #
# WebSocket connection manager
# --------------------------------------------------------------------------- #

class _WebSocketConnectionManager:
    """Manages connected WebSocket clients and broadcasts ticks."""

    def __init__(self) -> None:
        self._connections: dict[str, WebSocket] = {}
        self._client_symbols: dict[str, set[str]] = {}
        self._lock = asyncio.Lock()
        self._tick_queue: Optional[asyncio.Queue[dict[str, Any]]] = None
        self._broadcaster_task: Optional[asyncio.Task[None]] = None

    def set_tick_queue(self, queue: asyncio.Queue[dict[str, Any]]) -> None:
        self._tick_queue = queue

    async def start_broadcaster(self) -> None:
        """Start the background task that broadcasts ticks to clients."""

        if self._broadcaster_task is not None:
            return

        async def _broadcast() -> None:
            assert self._tick_queue is not None
            while True:
                tick = await self._tick_queue.get()
                await self._broadcast_tick(tick)

        self._broadcaster_task = asyncio.create_task(_broadcast())

    async def stop_broadcaster(self) -> None:
        """Stop the background broadcaster task."""

        if self._broadcaster_task is not None:
            self._broadcaster_task.cancel()
            try:
                await self._broadcaster_task
            except asyncio.CancelledError:
                pass
            self._broadcaster_task = None

    async def connect(self, client_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self._connections[client_id] = websocket
            self._client_symbols[client_id] = set()

    async def disconnect(self, client_id: str) -> None:
        async with self._lock:
            self._connections.pop(client_id, None)
            self._client_symbols.pop(client_id, None)

    async def subscribe(self, client_id: str, symbols: list[str]) -> None:
        async with self._lock:
            if client_id not in self._client_symbols:
                self._client_symbols[client_id] = set()
            self._client_symbols[client_id].update(symbols)

    async def unsubscribe(self, client_id: str, symbols: list[str]) -> None:
        async with self._lock:
            if client_id in self._client_symbols:
                self._client_symbols[client_id].difference_update(symbols)

    async def _broadcast_tick(self, tick: dict[str, Any]) -> None:
        symbol = tick.get("symbol", "")
        if not symbol:
            return

        message = {
            "type": "tick",
            "symbol": symbol,
            "exchange": tick.get("exchange", ""),
            "token": tick.get("token", ""),
            "last_traded_price": tick.get("last_traded_price"),
            "exchange_timestamp_iso": tick.get("exchange_timestamp_iso"),
            "received_at": tick.get("received_at"),
            "subscription_mode": tick.get("subscription_mode", "LTP"),
        }
        payload = json.dumps(message)

        async with self._lock:
            targets = [
                (cid, ws)
                for cid, ws in self._connections.items()
                if symbol in self._client_symbols.get(cid, set())
            ]

        for _cid, websocket in targets:
            try:
                await websocket.send_text(payload)
            except Exception:
                # Individual send failures don't stop other clients.
                pass

    async def send_status(self, client_id: str, connected: bool, symbols: list[str], note: Optional[str] = None) -> None:
        async with self._lock:
            websocket = self._connections.get(client_id)

        if websocket is None:
            return

        message = {
            "type": "status",
            "connected": connected,
            "subscribed_symbols": symbols,
        }
        if note:
            message["note"] = note

        try:
            await websocket.send_text(json.dumps(message))
        except Exception:
            pass

    async def send_error(self, client_id: str, message: str) -> None:
        async with self._lock:
            websocket = self._connections.get(client_id)

        if websocket is None:
            return

        payload = json.dumps({"type": "error", "message": message})
        try:
            await websocket.send_text(payload)
        except Exception:
            pass


manager = _WebSocketConnectionManager()


# --------------------------------------------------------------------------- #
# REST endpoints
# --------------------------------------------------------------------------- #

@router.get("/status", response_model=FeedStatusResponse)
def get_feed_status(
    service: LiveMarketService = Depends(get_live_market_service),
) -> FeedStatusResponse:
    """Return the current live feed connection status."""

    try:
        subscribed = service.get_subscribed_symbols()
        return FeedStatusResponse(
            connected=service.is_streaming(),
            subscribed_symbols=sorted(subscribed),
            source="websocket" if service.is_streaming() else "rest",
            note=(
                "NSE is closed (weekend). No live ticks expected."
                if not service.is_streaming()
                else None
            ),
        )
    except Exception as exc:
        logger.exception("Feed status check failed")
        return FeedStatusResponse(
            connected=False,
            subscribed_symbols=[],
            source="unavailable",
            note=str(exc),
        )


@router.get("/quote/{symbol}", response_model=QuoteResponse)
def get_single_quote(
    symbol: str,
    service: LiveMarketService = Depends(get_live_market_service),
) -> QuoteResponse:
    """Return the latest traded price for a single symbol (REST fallback)."""

    try:
        quote = service.get_ltp(symbol)
        return QuoteResponse(
            symbol=quote["symbol"],
            exchange=quote["exchange"],
            token=quote["token"],
            last_traded_price=quote["last_traded_price"],
            timestamp=quote.get("timestamp"),
            source="rest",
        )
    except LiveMarketDataError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:
        logger.exception("Single quote request failed")
        raise HTTPException(
            status_code=500, detail=f"Quote request failed: {exc}"
        )


@router.post("/quotes", response_model=dict[str, QuoteResponse])
def get_batch_quotes(
    request: SymbolsRequest,
    service: LiveMarketService = Depends(get_live_market_service),
) -> dict[str, QuoteResponse]:
    """Return live quotes for multiple symbols (individual REST calls).

    Angel One's batch getMarketData endpoint returns an empty response,
    so each symbol is quoted individually via ltpData().
    """

    results: dict[str, QuoteResponse] = {}
    errors: list[str] = []

    for symbol in request.symbols:
        try:
            quote = service.get_ltp(symbol)
            results[symbol] = QuoteResponse(
                symbol=quote["symbol"],
                exchange=quote["exchange"],
                token=quote["token"],
                last_traded_price=quote["last_traded_price"],
                timestamp=quote.get("timestamp"),
                source="rest",
            )
        except Exception as exc:
            errors.append(f"{symbol}: {exc}")

    if not results and errors:
        raise HTTPException(
            status_code=404,
            detail=f"No quotes available. Errors: {'; '.join(errors)}",
        )

    if errors:
        # Return partial results with a warning is not possible in the
        # response model, so log the errors and return what we have.
        logger.warning("Partial batch quote failures: %s", "; ".join(errors))

    return results


@router.post("/subscribe")
def subscribe_symbols(
    request: SymbolsRequest,
    service: LiveMarketService = Depends(get_live_market_service),
) -> dict[str, Any]:
    """Subscribe to live LTP updates for the given symbols."""

    try:
        result = service.subscribe(request.symbols)
        return {
            "subscribed": result,
            "streaming": service.is_streaming(),
        }
    except LiveMarketDataError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except Exception as exc:
        logger.exception("Subscribe failed")
        raise HTTPException(
            status_code=500, detail=f"Subscribe failed: {exc}"
        )


@router.post("/unsubscribe")
def unsubscribe_symbols(
    request: SymbolsRequest,
    service: LiveMarketService = Depends(get_live_market_service),
) -> dict[str, Any]:
    """Unsubscribe from live LTP updates for the given symbols."""

    try:
        result = service.unsubscribe(request.symbols)
        return {
            "unsubscribed": result,
            "streaming": service.is_streaming(),
        }
    except Exception as exc:
        logger.exception("Unsubscribe failed")
        raise HTTPException(
            status_code=500, detail=f"Unsubscribe failed: {exc}"
        )


# --------------------------------------------------------------------------- #
# WebSocket endpoint
# --------------------------------------------------------------------------- #

@router.websocket("/ws")
async def live_market_websocket(
    websocket: WebSocket,
    service: LiveMarketService = Depends(get_live_market_service),
) -> None:
    """WebSocket endpoint for streaming LTP ticks to connected clients.

    Protocol (client -> server):
        {"action": "subscribe", "symbols": ["RELIANCE.NS", "TCS.NS"]}
        {"action": "unsubscribe", "symbols": ["RELIANCE.NS"]}

    Protocol (server -> client):
        {"type": "tick", "symbol": "...", "last_traded_price": ..., ...}
        {"type": "status", "connected": true, "subscribed_symbols": [...]}
        {"type": "error", "message": "..."}
    """

    import uuid

    client_id = str(uuid.uuid4())
    logger.info(
        "Frontend WebSocket client connecting: %s", client_id[:8]
    )
    await manager.connect(client_id, websocket)

    # Ensure the service stream is running for this client.
    if not service.is_streaming():
        logger.info(
            "Live market stream not running; starting for client %s.",
            client_id[:8],
        )
        try:
            await run_in_threadpool(service.start_stream, wait_timeout=30.0)
        except Exception as exc:
            logger.warning(
                "Failed to start live stream for client %s: %s",
                client_id[:8],
                exc,
            )
            await manager.send_error(
                client_id, f"Failed to start live stream: {exc}"
            )
            await manager.disconnect(client_id)
            await websocket.close(code=1011)
            return

    await manager.subscribe(client_id, service.get_subscribed_symbols())
    await manager.send_status(
        client_id,
        connected=service.is_streaming(),
        symbols=sorted(service.get_subscribed_symbols()),
    )
    logger.info(
        "Frontend WebSocket client %s connected and subscribed to %d symbols.",
        client_id[:8],
        len(service.get_subscribed_symbols()),
    )

    try:
        while True:
            raw = await websocket.receive_text()
            try:
                message = json.loads(raw)
            except json.JSONDecodeError:
                await manager.send_error(client_id, "Invalid JSON message.")
                continue

            action = message.get("action")
            symbols = message.get("symbols", [])

            if not isinstance(symbols, list) or not symbols:
                await manager.send_error(
                    client_id, "symbols must be a non-empty list."
                )
                continue

            if action == "subscribe":
                try:
                    await run_in_threadpool(service.subscribe, symbols)
                    await manager.subscribe(client_id, symbols)
                    await manager.send_status(
                        client_id,
                        connected=service.is_streaming(),
                        symbols=sorted(service.get_subscribed_symbols()),
                    )
                except Exception as exc:
                    await manager.send_error(
                        client_id, f"Subscribe failed: {exc}"
                    )

            elif action == "unsubscribe":
                try:
                    await run_in_threadpool(service.unsubscribe, symbols)
                    await manager.unsubscribe(client_id, symbols)
                    await manager.send_status(
                        client_id,
                        connected=service.is_streaming(),
                        symbols=sorted(service.get_subscribed_symbols()),
                    )
                except Exception as exc:
                    await manager.send_error(
                        client_id, f"Unsubscribe failed: {exc}"
                    )

            elif action == "ping":
                await manager.send_status(
                    client_id,
                    connected=service.is_streaming(),
                    symbols=sorted(service.get_subscribed_symbols()),
                )

            else:
                await manager.send_error(
                    client_id, f"Unknown action: {action}"
                )

    except WebSocketDisconnect:
        logger.info(
            "Frontend WebSocket client %s disconnected.", client_id[:8]
        )
    except Exception as exc:
        logger.exception("WebSocket error for client %s", client_id[:8])
    finally:
        await manager.disconnect(client_id)
        try:
            await websocket.close()
        except Exception:
            pass


# --------------------------------------------------------------------------- #
# Tick callback bridge (called by LiveMarketService on_tick)
# --------------------------------------------------------------------------- #

def _on_tick(tick: dict[str, Any]) -> None:
    """Callback invoked by LiveMarketService for each incoming tick.

    Puts the tick into the asyncio queue for the WebSocket broadcaster.
    This runs in a background thread, so we use loop.call_soon_threadsafe.
    """

    queue = manager._tick_queue
    if queue is None:
        return

    loop = asyncio.get_event_loop()
    loop.call_soon_threadsafe(queue.put_nowait, tick)
