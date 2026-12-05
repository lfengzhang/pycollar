"""Strategy source, batch analysis and signal scanning."""
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from core.engine import BacktestEngine
from core.errors import internal_error

router = APIRouter(prefix='/api/strategy')

CORE_DIR = Path(__file__).resolve().parents[1] / 'core'
STRATEGY_CODE_MODULES = (
    ('strategy.py', '主策略模块 (strategy.py)'),
    ('strategy_dkx.py', 'DKX 多空线策略 (strategy_dkx.py)'),
    ('strategy_rr3.py', '20/55 ATR 盈亏比策略 (strategy_rr3.py)'),
    ('strategy_base.py', '策略基类 (strategy_base.py)'),
    ('ma5_55_cross.py', '5/55 均线交叉策略 (ma5_55_cross.py)'),
    ('ma20_60_cross.py', '20/60 均线交叉策略 (ma20_60_cross.py)'),
)
_STRATEGY_MODULE_FILES = {key for key, _ in STRATEGY_CODE_MODULES}


@router.get('/code')
def get_strategy_code(module: str = 'strategy.py'):
    if module not in _STRATEGY_MODULE_FILES:
        raise HTTPException(status_code=400, detail='不支持的策略模块')
    try:
        code = (CORE_DIR / module).read_text(encoding='utf-8')
        return {
            "module": module,
            "code": code,
            "modules": [{"key": key, "label": label} for key, label in STRATEGY_CODE_MODULES],
        }
    except Exception:
        raise internal_error('策略代码读取失败，请稍后重试') from None


class BatchAnalyzeRequest(BaseModel):
    symbols: List[str]
    period: str
    market_type: str = "futures"
    strategy_params: Dict[str, Any]
    strategy_name: str = "TrendFollowingStrategy"
    data_provider: Literal['akshare', 'tqsdk', 'gm', 'tdx'] = 'akshare'
    data_source: Literal['main', 'weighted'] = 'main'
    synthesize_60: bool = False


@router.post('/batch-analyze')
def batch_analyze(request: BatchAnalyzeRequest):
    engine = BacktestEngine()
    results = engine.analyze_batch(
        symbols=request.symbols,
        period=request.period,
        strategy_params=request.strategy_params,
        strategy_name=request.strategy_name,
        market_type=request.market_type,
        data_provider=request.data_provider,
        data_source=request.data_source, synthesize_60=request.synthesize_60
    )
    return {"results": results}


class StrategyDetailRequest(BaseModel):
    symbol: str
    period: str
    strategy_name: str
    strategy_params: Dict[str, Any]
    market_type: Literal['futures', 'stock'] = 'futures'
    data_provider: Literal['akshare', 'tqsdk', 'gm', 'tdx'] = 'akshare'
    data_source: Literal['main', 'weighted'] = 'main'
    start_date: Optional[str] = None
    as_of: Optional[str] = None
    history_start: Optional[str] = None
    daily_history_start: Optional[str] = None
    synthesize_60: bool = False


@router.post('/detail')
def strategy_detail(request: StrategyDetailRequest):
    result = BacktestEngine().analyze_detail(**request.model_dump())
    if 'error' in result:
        raise HTTPException(status_code=400, detail=result['error'])
    return result


class ScanRequest(BaseModel):
    symbols: List[str] = Field(min_length=1)
    period: Literal['1', '5', '15', '30', '60', 'daily', 'weekly']
    scan_window: int = Field(ge=1, le=10000)
    market_type: Literal['futures', 'stock'] = 'futures'
    strategy_params: Dict[str, Any]
    strategy_name: str = "TrendFollowingStrategy"
    data_provider: Literal['akshare', 'tqsdk', 'gm', 'tdx'] = 'akshare'
    data_source: Literal['main', 'weighted'] = 'main'
    synthesize_60: bool = False


@router.post('/scan')
def scan_strategy(request: ScanRequest):
    return {"results": BacktestEngine().scan_signals(**request.model_dump())}
