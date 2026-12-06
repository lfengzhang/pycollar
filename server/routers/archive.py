"""Saved backtest archives: save, query, detail and delete."""
import datetime
import logging
from typing import Annotated, Any, Dict, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import desc
from sqlalchemy.orm import Session

from core.database import BacktestRecord
from core.errors import internal_error
from core.history import archive_page, history_page, summary, summary_query
from dependencies import get_db

router = APIRouter(prefix='/api/backtest')
logger = logging.getLogger(__name__)


class SaveBacktestRequest(BaseModel):
    symbol: str
    period: str
    strategy_name: str
    strategy_params: Dict[str, Any]
    initial_cash: Optional[float] = None
    final_value: Optional[float] = None
    net_profit: Optional[float] = None
    return_rate: Optional[float] = None
    sharpe_ratio: Optional[float] = None
    max_drawdown: Optional[float] = None
    total_trades: Optional[int] = None
    win_rate: Optional[float] = None
    detail_data: Dict[str, Any]


@router.post("/save")
def save_backtest_result(request: SaveBacktestRequest, db: Session = Depends(get_db)):
    try:
        record = BacktestRecord(
            symbol=request.symbol,
            period=request.period,
            strategy_name=request.strategy_name,
            strategy_params=request.strategy_params,
            initial_cash=request.initial_cash,
            final_value=request.final_value,
            net_profit=request.net_profit,
            return_rate=request.return_rate,
            sharpe_ratio=request.sharpe_ratio,
            max_drawdown=request.max_drawdown,
            total_trades=request.total_trades,
            win_rate=request.win_rate,
            detail_data=request.detail_data,
            is_optimized=0
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return {"status": "success", "id": record.id}
    except Exception:
        db.rollback()
        raise internal_error('回测保存失败，请稍后重试') from None


@router.get("/list")
def list_backtests(db: Session = Depends(get_db), *,
                   limit: Annotated[int, Query(ge=1, le=5000)] = 5000):
    try:
        records = (summary_query(db)
                   .order_by(desc(BacktestRecord.timestamp), desc(BacktestRecord.id))
                   .limit(limit).all())
        return [summary(record) for record in records]
    except Exception:
        raise internal_error('历史记录读取失败，请稍后重试') from None


@router.get('/history')
def paged_backtests(cursor: Annotated[Optional[int], Query(gt=0)] = None,
                    limit: Annotated[int, Query(ge=1, le=500)] = 200,
                    db: Session = Depends(get_db)):
    return history_page(db, cursor=cursor, limit=limit)


@router.get('/archive')
def get_backtest_archive(page: Annotated[int, Query(ge=1)] = 1,
                         limit: Annotated[int, Query(ge=1, le=100)] = 10,
                         query: Annotated[str, Query(max_length=100)] = '', symbol: str | None = None,
                         strategy: str | None = None, outcome: Literal['profit', 'loss', 'flat'] | None = None,
                         start: datetime.date | None = None, end: datetime.date | None = None,
                         sort: Literal['savedAt', 'returnPct', 'netProfit', 'drawdownPct'] = 'savedAt',
                         direction: Literal['asc', 'desc'] = 'desc', charts: bool = True,
                         alias_symbols: Annotated[list[str] | None, Query(max_length=200)] = None,
                         alias_strategies: Annotated[list[str] | None, Query(max_length=200)] = None,
                         db: Session = Depends(get_db)):
    return archive_page(db, page=page, limit=limit, query=query, symbol=symbol, strategy=strategy, outcome=outcome,
                        start=start, end=end, sort=sort, direction=direction, charts=charts,
                        alias_symbols=alias_symbols or (), alias_strategies=alias_strategies or ())


@router.get("/{record_id}")
def get_backtest_detail(record_id: int, db: Session = Depends(get_db)):
    try:
        record = db.query(BacktestRecord).filter(BacktestRecord.id == record_id).first()
        if not record:
            raise HTTPException(status_code=404, detail="Record not found")

        # 基础 metrics 从数据库列获取
        metrics = {
            "initial_cash": record.initial_cash,
            "final_value": record.final_value,
            "net_profit": record.net_profit,
            "return_rate": record.return_rate,
            "sharpe_ratio": record.sharpe_ratio,
            "max_drawdown": record.max_drawdown,
            "total_trades": record.total_trades,
            "win_rate": record.win_rate
        }

        # 从 detail_data 中合并更多 metrics (如 max_capital_usage 等)
        # 优先使用 detail_data 中的数据，因为它包含更完整的指标字段
        if record.detail_data and isinstance(record.detail_data, dict):
            saved_metrics = record.detail_data.get("metrics", {})
            if saved_metrics:
                metrics.update(saved_metrics)

        return {
            "id": record.id,
            "timestamp": record.timestamp,
            "symbol": record.symbol,
            "period": record.period,
            "strategy_name": record.strategy_name,
            "strategy_params": record.strategy_params,
            "metrics": metrics,
            "detail_data": record.detail_data
        }
    except HTTPException:
        raise
    except Exception:
        raise internal_error('回测详情读取失败，请稍后重试') from None


@router.delete("/{record_id}")
def delete_backtest(record_id: int, db: Session = Depends(get_db)):
    try:
        record = db.query(BacktestRecord).filter(BacktestRecord.id == record_id).first()
        if not record:
            raise HTTPException(status_code=404, detail="Record not found")
        db.delete(record)
        db.commit()
        return {"status": "success", "message": "Record deleted"}
    except HTTPException:
        raise
    except Exception:
        db.rollback()
        raise internal_error('回测删除失败，请稍后重试') from None
