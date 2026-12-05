"""Saved simulation sessions and replay market payloads."""
from typing import Annotated, List, Literal, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from core.database import SimulationRecord
from core.simulated_market import load_replay_daily, load_replay_market
from core.simulation_history import (SnapshotConflict, save_snapshot, simulation_page,
                                     summarize as simulation_summary)
from dependencies import get_db

router = APIRouter(prefix='/api')


class SimulationOrder(BaseModel):
    date: str = Field(min_length=10, max_length=32)
    action: Literal['开多', '开空', '加多', '加空', '减多', '减空', '平多', '平空']
    price: float = Field(gt=0, allow_inf_nan=False)
    size: int = Field(ge=1, le=1000000)
    fee: float = Field(ge=0, allow_inf_nan=False)
    pnl: Optional[float] = Field(default=None, allow_inf_nan=False)
    stopPrice: Optional[float] = Field(default=None, gt=0, allow_inf_nan=False)


class SimulationPosition(BaseModel):
    direction: Literal[1, -1]
    price: float = Field(gt=0, allow_inf_nan=False)
    size: int = Field(ge=1, le=1000000)
    date: str = Field(min_length=10, max_length=32)
    entryFee: float = Field(ge=0, allow_inf_nan=False)
    stopPrice: Optional[float] = Field(default=None, gt=0, allow_inf_nan=False)
    stopLots: Optional[int] = Field(default=None, ge=1, strict=True)


class SimulationSnapshot(BaseModel):
    revision: int = Field(ge=1)
    symbol: str = Field(min_length=2, max_length=24, pattern=r'^[A-Za-z]+(?:0|\d{4})$')
    data_provider: Literal['akshare', 'tqsdk', 'gm', 'tdx']
    data_source: Literal['main', 'weighted'] = 'main'
    period: Literal['5', '60'] = '60'
    synthesize_60: bool = False
    start_date: str = Field(min_length=10, max_length=32)
    current_time: str = Field(min_length=10, max_length=32)
    current_price: float = Field(gt=0, allow_inf_nan=False)
    initial_cash: float = Field(gt=0, allow_inf_nan=False)
    balance: float = Field(allow_inf_nan=False)
    multiplier: float = Field(gt=0, allow_inf_nan=False)
    margin_rate: float = Field(gt=0, le=1, allow_inf_nan=False)
    fee: float = Field(ge=0, allow_inf_nan=False)
    position: Optional[SimulationPosition] = None
    orders: List[SimulationOrder] = Field(max_length=10000)


class SimulatedMarketRequest(BaseModel):
    data_source: Literal['main', 'weighted'] = 'main'
    symbol: str = Field(min_length=2, max_length=24, pattern=r'^[A-Za-z]+(?:0|\d{4})$')
    start_date: Optional[str] = Field(default=None, min_length=10, max_length=10, pattern=r'^\d{4}-\d{2}-\d{2}$')
    synthesize_60: bool = False
    data_provider: Literal['akshare', 'tqsdk', 'gm', 'tdx'] = 'tqsdk'
    period: Literal['5', '60'] = '60'


class SimulatedDailyRequest(BaseModel):
    data_source: Literal['main', 'weighted'] = 'main'
    symbol: str = Field(min_length=2, max_length=24, pattern=r'^[A-Za-z]+(?:0|\d{4})$')
    start_date: str = Field(min_length=10, max_length=10, pattern=r'^\d{4}-\d{2}-\d{2}$')
    data_provider: Literal['akshare', 'tqsdk', 'gm', 'tdx'] = 'tqsdk'


def normalize_simulation_record_id(record_id: str):
    try:
        return str(UUID(record_id))
    except (ValueError, AttributeError):
        raise HTTPException(status_code=400, detail='模拟记录编号无效') from None


@router.post('/simulated-market/daily')
def simulated_daily(request: SimulatedDailyRequest):
    try:
        return load_replay_daily(**request.model_dump())
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from None


@router.post('/simulated-market')
def simulated_market(request: SimulatedMarketRequest):
    try:
        return load_replay_market(**request.model_dump())
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from None


@router.put('/simulation-records/{record_id}')
def put_simulation_record(record_id: str, snapshot: SimulationSnapshot, db: Session = Depends(get_db)):
    canonical_id = normalize_simulation_record_id(record_id)
    try:
        save_snapshot(db, canonical_id, snapshot.revision, snapshot.model_dump(mode='json'))
    except SnapshotConflict as error:
        raise HTTPException(status_code=409, detail=str(error)) from None
    return {'id': canonical_id, 'status': 'saved'}


@router.get('/simulation-records')
def list_simulation_records(db: Session = Depends(get_db), *,
                            page: Annotated[int, Query(ge=1)] = 1,
                            limit: Annotated[int, Query(ge=1, le=100)] = 10,
                            query: Annotated[str, Query(max_length=100)] = '',
                            provider: Literal['tqsdk', 'gm', 'akshare', 'tdx'] | None = None,
                            position: bool | None = None, sort: str = 'updated_at',
                            direction: Literal['asc', 'desc'] = 'desc'):
    return simulation_page(db, page=page, limit=limit, query=query, provider=provider,
                           position=position, sort=sort, direction=direction)


@router.get('/simulation-records/{record_id}')
def get_simulation_record(record_id: str, db: Session = Depends(get_db)):
    row = db.get(SimulationRecord, normalize_simulation_record_id(record_id))
    if row is None:
        raise HTTPException(status_code=404, detail='模拟记录不存在')
    return simulation_summary(row, detail=True)


@router.delete('/simulation-records/{record_id}')
def delete_simulation_record(record_id: str, db: Session = Depends(get_db)):
    row = db.get(SimulationRecord, normalize_simulation_record_id(record_id))
    if row is None:
        raise HTTPException(status_code=404, detail='模拟记录不存在')
    db.delete(row)
    db.commit()
    return {'status': 'deleted'}
