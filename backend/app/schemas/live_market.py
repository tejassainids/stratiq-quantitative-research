"""Response/request schemas for live market data endpoints."""

from typing import Literal, Optional

from pydantic import BaseModel, Field


class SymbolRequest(BaseModel):
    """Single symbol request."""

    symbol: str = Field(min_length=1, max_length=30)


class SymbolsRequest(BaseModel):
    """Multiple symbol request."""

    symbols: list[str] = Field(min_length=1, max_length=100)


class QuoteResponse(BaseModel):
    """Normalized live quote response."""

    symbol: str
    exchange: str
    token: str
    last_traded_price: float
    timestamp: Optional[str] = None
    source: Literal["websocket", "rest"] = "rest"


class FeedStatusResponse(BaseModel):
    """Live feed connection status."""

    connected: bool
    subscribed_symbols: list[str]
    source: Literal["websocket", "rest", "unavailable"] = "unavailable"
    note: Optional[str] = None


class SubscribeRequest(BaseModel):
    """WebSocket subscription request from client."""

    action: Literal["subscribe", "unsubscribe"]
    symbols: list[str] = Field(min_length=1, max_length=50)


class TickMessage(BaseModel):
    """Normalized tick message pushed to WebSocket clients."""

    type: Literal["tick"] = "tick"
    symbol: str
    exchange: str
    token: str
    last_traded_price: float
    exchange_timestamp_ms: Optional[int] = None
    exchange_timestamp_iso: Optional[str] = None
    received_at: str
    subscription_mode: str = "LTP"


class StatusMessage(BaseModel):
    """Feed status message pushed to WebSocket clients."""

    type: Literal["status"] = "status"
    connected: bool
    subscribed_symbols: list[str]
    note: Optional[str] = None


class ErrorMessage(BaseModel):
    """Error message pushed to WebSocket clients."""

    type: Literal["error"] = "error"
    message: str
