"""A-Grade backtests and the Keep Simple v2.0 engine."""
import datetime
from typing import Literal, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from core.a_grade_backtest import run_a_grade_backtest
from core.constants import DEFAULT_FIXED_LOTS, DEFAULT_INITIAL_CASH
from core.errors import internal_error
from core.gm_provider import SUPPORTED as GM_SUPPORTED
from core.keep_simple_v2_report import run_keep_simple_v2_backtest

router = APIRouter(prefix='/api/a-grade')


def _default_data_provider():
    """掘金仅 Windows 可用；其他平台默认天勤，与前端的默认选项一致。"""
    return 'gm' if GM_SUPPORTED else 'tqsdk'


class AGradeBacktestRequest(BaseModel):
    symbol: str = Field(min_length=2, max_length=24, pattern=r'^[A-Za-z]+(?:0|\d{4})$')
    start_date: str = Field(default='2026-08-23', min_length=10, max_length=10)
    end_date: Optional[str] = Field(default=None, min_length=10, max_length=10)
    data_provider: Literal['akshare', 'tqsdk', 'gm', 'tdx'] = Field(default_factory=_default_data_provider)
    min_score: int = Field(default=5, ge=4, le=6)
    require_oi_inflow: bool = False
    stop_multiplier: float = Field(default=1.2, ge=0.5, le=3.0, allow_inf_nan=False)
    wick_buffer: float = Field(default=4.0, ge=0.0, le=50.0, allow_inf_nan=False)
    be_r: float = Field(default=1.0, ge=0.5, le=3.0, allow_inf_nan=False)
    tp_r: float = Field(default=3.0, ge=1.5, le=8.0, allow_inf_nan=False)
    partial_tp_r: Optional[float] = Field(default=None, ge=1.0, le=5.0, allow_inf_nan=False)
    synthesize_60: bool = False
    require_risk_checks: bool = True
    round_trip_cost: float = Field(default=0.0, ge=0.0, allow_inf_nan=False)


class KeepSimpleCalendarEvent(BaseModel):
    time: datetime.datetime
    title: str = Field(min_length=1, max_length=160)
    importance: int = Field(default=4, ge=1, le=4)
    known_at: datetime.datetime | None = None


class KeepSimpleCalendar(BaseModel):
    covered_from: datetime.datetime
    covered_to: datetime.datetime
    events: list[KeepSimpleCalendarEvent] = Field(max_length=5000)


class KeepSimpleV2BacktestRequest(BaseModel):
    symbol: str = Field(min_length=2, max_length=24, pattern=r'^[A-Za-z]+(?:0|99)$')
    contract_month: str = Field(pattern=r'^\d{2}(0[1-9]|1[0-2])$')
    start_date: datetime.date | None = None
    end_date: datetime.date | None = None
    data_provider: Literal['tqsdk', 'gm', 'tdx'] = 'tqsdk'
    initial_cash: float = Field(default=DEFAULT_INITIAL_CASH, gt=0, allow_inf_nan=False)
    planned_lots: int = Field(default=DEFAULT_FIXED_LOTS, ge=1, le=100_000)
    scale_in: bool = False
    macro_calendar: KeepSimpleCalendar | None = None


@router.post('/backtest')
def a_grade_backtest(request: AGradeBacktestRequest):
    try:
        return run_a_grade_backtest(**request.model_dump())
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from None
    except Exception:
        raise internal_error('A级单回测计算失败，请稍后重试') from None


@router.post('/keep-simple-v2')
def keep_simple_v2_backtest(request: KeepSimpleV2BacktestRequest):
    try:
        return run_keep_simple_v2_backtest(**request.model_dump())
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from None
    except ConnectionError:
        raise HTTPException(status_code=503, detail='行情连接失败，请稍后重试或切换行情源') from None
    except Exception:
        raise internal_error('Keep Simple v2.0 回测计算失败，请稍后重试') from None
