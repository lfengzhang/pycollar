"""Candle similarity and moving-average cross statistics."""
import logging
from typing import List, Literal, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from core.candle_compare import compare_market_candles
from core.cross_probability import market_cross_probability

router = APIRouter(prefix='/api/candles')
logger = logging.getLogger(__name__)


class CandleCompareRequest(BaseModel):
    symbol: str = Field(min_length=2, max_length=24)
    period: Literal['daily', '1', '5', '15', '30', '60'] = 'daily'
    data_provider: Literal['akshare', 'tqsdk', 'gm', 'tdx'] = 'tqsdk'
    data_source: Literal['main', 'weighted'] = 'main'
    window_size: int = Field(default=50, ge=10, le=500)
    top_k: int = Field(default=5, ge=1, le=20)
    min_similarity: float = Field(default=0, ge=0, le=100, allow_inf_nan=False)
    continuation_bars: int = Field(default=20, ge=0, le=200)
    exclude_overlapping_samples: bool = False
    ma_periods: List[Literal[20, 60, 144]] = Field(default_factory=list, max_length=3)
    target_end: Optional[str] = None
    search_start: Optional[str] = None
    search_end: Optional[str] = None
    synthesize_60: bool = False


class CrossProbabilityRequest(BaseModel):
    symbol: str = Field(min_length=2, max_length=24)
    period: Literal['daily', '1', '5', '15', '30', '60'] = 'daily'
    data_provider: Literal['akshare', 'tqsdk', 'gm', 'tdx'] = 'tqsdk'
    data_source: Literal['main', 'weighted'] = 'main'
    pairs: List[Literal['20/55', '20/144', '55/144']] = Field(min_length=1, max_length=3)
    observation_bars: Optional[int] = Field(default=None, strict=True, ge=1, le=10000)
    observation_delay: int = Field(default=0, strict=True, ge=0, le=10000)
    reverse_exit: bool = False
    optimize: bool = False
    max_search_bars: int = Field(default=200, strict=True, ge=1, le=1000)
    start: Optional[str] = None
    end: Optional[str] = None
    synthesize_60: bool = False


@router.post('/cross-probability')
def cross_probability(request: CrossProbabilityRequest):
    try:
        return market_cross_probability(**request.model_dump())
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from None
    except Exception:
        logger.exception('Cross probability calculation failed')
        raise HTTPException(status_code=502, detail='行情分析暂时失败，请检查数据源或稍后重试') from None


@router.post('/compare')
def compare_candles(request: CandleCompareRequest):
    try:
        return compare_market_candles(**request.model_dump())
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from None
    except Exception:
        raise HTTPException(status_code=502, detail='行情对比暂时失败，请检查数据源或稍后重试') from None
