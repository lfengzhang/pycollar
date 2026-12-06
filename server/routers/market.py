"""Market catalog, quotes and provider status."""
import datetime
import logging
from typing import Literal

import akshare as ak
from fastapi import APIRouter, HTTPException

from core.data_loader import fetch_futures_data
from core.errors import internal_error
from core.futures_fundamentals import fetch_futures_fundamentals
from core.gm_provider import fetch_gm_contracts, fetch_gm_quote
from core.gm_provider import provider_status as gm_provider_status
from core.market_cache import MarketCache, ResourceValue
from core.market_quotes import get_market_quotes
from core.symbols import build_symbol_catalog
from core.tdx_provider import fetch_tdx_contracts, fetch_tdx_quote
from core.tdx_provider import provider_status as tdx_provider_status
from core.tq_provider import fetch_tq_contracts, fetch_tq_quote, provider_status, tq_symbol

router = APIRouter(prefix='/api')
logger = logging.getLogger(__name__)


@router.get('/data/providers')
def get_data_providers():
    return {"tqsdk": provider_status(), "gm": gm_provider_status(), "tdx": tdx_provider_status()}


@router.get('/futures/contracts')
def get_futures_contracts(symbol: str, data_provider: Literal['tqsdk', 'gm', 'tdx'] = 'tqsdk'):
    try:
        resolved = tq_symbol(symbol)
        if not resolved.startswith('KQ.m@'):
            raise ValueError('请选择期货品种后查询具体合约')
        loader = {'gm': fetch_gm_contracts, 'tdx': fetch_tdx_contracts}.get(data_provider, fetch_tq_contracts)
        version = 'v3' if data_provider == 'tdx' else 'v2'
        return MarketCache().resource(f'contracts:{version}:{data_provider}:{resolved}',
            lambda: {'contracts': loader(symbol)}, ttl=3600)
    except ConnectionError as error:
        raise HTTPException(status_code=503, detail=str(error)) from None
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from None


@router.get('/futures/fundamentals')
def get_futures_fundamentals(symbol: str, contract: str = None):
    try:
        key = f'fundamentals:v2:{symbol.strip().upper()}:{(contract or "").strip().upper()}'
        return MarketCache().resource(key, lambda: fetch_futures_fundamentals(symbol, contract), ttl=600)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from None


@router.get('/market/oil-quotes', include_in_schema=False)
@router.get('/market/quotes')
def market_quotes(refresh: bool = False):
    return get_market_quotes(refresh=refresh)


@router.get('/symbols')
def get_symbols(market_type: str = 'futures'):
    if market_type not in ('futures', 'stock'):
        return {"error": "Invalid market_type"}
    cache_key = 'symbols:v3:futures' if market_type == 'futures' else 'symbols:v1:stock'

    def load_catalog():
        payload, complete = build_symbol_catalog(market_type)
        # A stock catalog built from the offline fallback is cached briefly only.
        if market_type == 'stock' and not complete:
            return ResourceValue(payload, ttl=60, fallback=True)
        return payload

    return MarketCache().resource(cache_key, load_catalog,
                                  ttl=86400 if market_type == 'futures' else 21600)


@router.get('/quote/latest')
def get_latest_quote(symbol: str, market_type: str = 'futures', data_source: str = 'main',
                     data_provider: Literal['akshare', 'tqsdk', 'gm', 'tdx'] = 'akshare'):
    try:
        if data_provider == 'tqsdk':
            if market_type != 'futures':
                raise ValueError('天勤免费版在本平台仅支持期货')
            return fetch_tq_quote(symbol, data_source)
        if data_provider == 'gm':
            return fetch_gm_quote(symbol, data_source,
                                  **({'market_type': market_type} if market_type != 'futures' else {}))
        if data_provider == 'tdx':
            if market_type != 'futures':
                raise ValueError('通达信直连在本平台当前仅支持期货')
            return fetch_tdx_quote(symbol, data_source)
        if market_type == 'stock':
            # 股票日线 (使用最近一年的数据以加快速度)
            start_dt = (datetime.datetime.now() - datetime.timedelta(days=365)).strftime("%Y%m%d")
            end_dt = (datetime.datetime.now() + datetime.timedelta(days=30)).strftime("%Y%m%d")
            code = symbol[-6:]
            try:
                df = ak.stock_zh_a_hist(symbol=code, period="daily", start_date=start_dt, end_date=end_dt,
                                        adjust="qfq")
                if df is None or df.empty:
                    raise ValueError("Empty dataframe from EastMoney")
                latest = df.iloc[-1]
                price = float(latest['收盘'])
                date = str(latest['日期'])
            except Exception as e:
                logger.warning('EastMoney quote failed, trying Sina: %s', e)
                df = ak.stock_zh_a_daily(symbol=symbol, start_date=start_dt, end_date=end_dt, adjust="qfq")
                if df is None or df.empty:
                    raise HTTPException(status_code=404, detail="Symbol not found in both sources")
                latest = df.iloc[-1]
                price = float(latest['close'])
                date = str(latest['date'])
        else:
            frame = fetch_futures_data(symbol, period='daily', data_source=data_source)
            price = float(frame.Close.iloc[-1])
            date = str(frame.index[-1].date())

        return {
            "symbol": symbol,
            "price": price,
            "date": date
        }
    except HTTPException:
        raise
    except ConnectionError as e:
        raise HTTPException(status_code=503, detail=str(e)) from None
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception:
        raise internal_error('行情读取失败，请稍后重试') from None
