
"""Stock analysis and screening API endpoints."""

from fastapi import APIRouter, Depends, HTTPException

from backend.app.schemas.analysis import (
    AnalysisRequest,
    ScreeningRequest,
)
from backend.app.services.quant_service import (
    QuantService,
    get_quant_service,
)

router = APIRouter(
    prefix="/analysis",
    tags=["Quantitative Analysis"],
)


@router.post("/stock")
def analyze_stock(
    request: AnalysisRequest,
    service: QuantService = Depends(get_quant_service),
):
    try:
        result = service.analyze_stock(
            symbol=request.symbol,
            trading_style=request.trading_style,
            capital=request.capital,
            portfolio_positions=request.portfolio_positions,
        )

        return result

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Stock analysis failed: {exc}",
        )


@router.post("/screen")
def screen_stocks(
    request: ScreeningRequest,
    service: QuantService = Depends(get_quant_service),
):
    try:
        return service.screen_stocks(
            symbols=request.symbols,
            trading_style=request.trading_style,
            capital=request.capital,
            min_score=request.min_score,
            portfolio_positions=request.portfolio_positions,
        )

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Stock screening failed: {exc}",
        )
