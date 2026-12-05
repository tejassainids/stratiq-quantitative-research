"""FastAPI application entry point for STRATIQ."""

import asyncio
import logging
import os
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.api.routes.analysis import router as analysis_router
from backend.app.api.routes.live_market import (
    router as live_market_router,
    manager as live_market_manager,
    set_live_market_service,
)

from src.data.live_market_service import LiveMarketService
from src.data.angelone_provider import AngelOneProvider

logger = logging.getLogger("stratiq.app")

_live_market_service: Optional[LiveMarketService] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize live market service on startup, close on shutdown."""

    global _live_market_service

    loop = asyncio.get_event_loop()
    tick_queue: asyncio.Queue = asyncio.Queue()
    live_market_manager.set_tick_queue(tick_queue)

    def _on_tick(tick: dict) -> None:
        loop.call_soon_threadsafe(tick_queue.put_nowait, tick)

    def _build_service() -> LiveMarketService:
        provider = AngelOneProvider()
        return LiveMarketService(
            data_provider=provider,
            on_tick=_on_tick,
        )

    # Authentication and WebSocket setup can block; run in thread pool.
    service = None
    try:
        service = await loop.run_in_executor(None, _build_service)
    except ValueError as exc:
        # Missing Angel One credentials in environment/.env
        logger.warning(
            "Live market service not initialized: missing Angel One "
            "credentials. Set ANGELONE_API_KEY, ANGELONE_CLIENT_CODE, "
            "ANGELONE_PIN and ANGELONE_TOTP_SECRET environment variables. "
            "Live market endpoints will return 503 until credentials are "
            "configured."
        )
    except ConnectionError as exc:
        # Angel One authentication failed (invalid credentials or network)
        logger.warning(
            "Live market service not initialized: Angel One authentication "
            "failed. Verify Angel One credentials and network connectivity. "
            "Live market endpoints will return 503."
        )
    except Exception as exc:
        # Any other unexpected failure (instrument download, etc.)
        logger.warning(
            "Live market service could not be initialized: %s", exc
        )

    if service is not None:
        _live_market_service = service
        set_live_market_service(service)
        await live_market_manager.start_broadcaster()
        logger.info(
            "Live market service initialized successfully. "
            "REST quotes and WebSocket streaming available."
        )
    else:
        logger.warning(
            "Live market service unavailable. REST quote and WebSocket "
            "streaming endpoints will return 503 until initialization "
            "succeeds."
        )

    yield

    # Shutdown.
    if _live_market_service is not None:
        try:
            await loop.run_in_executor(None, _live_market_service.stop_stream)
        except Exception:
            pass
        await live_market_manager.stop_broadcaster()


app = FastAPI(
    title="STRATIQ Quantitative Research API",
    description="API for quantitative stock analysis, screening, forecasting and risk management.",
    version="1.0.0",
    telemetry={"logs": False},
    lifespan=lifespan,
)

# Configure allowed frontend origins through environment variables.
# Local development origins are included by default.
frontend_origins = os.getenv(
    "STRATIQ_FRONTEND_ORIGINS",
    "http://localhost:3000,http://127.0.0.1:3000,"
    "http://localhost:3001,http://127.0.0.1:3001",
)

allowed_origins = [
    origin.strip()
    for origin in frontend_origins.split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(
    analysis_router,
    prefix="/api/v1",
    tags=["Quantitative Analysis"],
)

app.include_router(
    live_market_router,
    prefix="/api/v1",
    tags=["Live Market Data"],
)


@app.get("/", tags=["System"])
def root():
    return {
        "application": "STRATIQ Quantitative Research API",
        "version": "1.0.0",
        "status": "running",
        "docs": "/docs",
    }


@app.get("/api/v1/health", tags=["System"])
def health_check():
    return {
        "status": "healthy",
        "service": "STRATIQ Quantitative Research API",
    }
