
"""FastAPI application entry point for STRATIQ."""

import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.api.routes.analysis import router as analysis_router


app = FastAPI(
    title="STRATIQ Quantitative Research API",
    description="API for quantitative stock analysis, screening, forecasting and risk management.",
    version="1.0.0",
    telemetry={"logs": False},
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
