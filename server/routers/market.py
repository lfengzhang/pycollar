"""Market catalog, quotes and provider status."""
import datetime
from typing import Literal

import akshare as ak
from fastapi import APIRouter, HTTPException

from core.constants import FUTURES_MULTIPLIERS, FUTURES_NAMES
from core.data_loader import fetch_futures_data
from core.errors import internal_error
from core.futures_fundamentals import fetch_futures_fundamentals
from core.gm_provider import fetch_gm_contracts, fetch_gm_quote
from core.gm_provider import provider_status as gm_provider_status
from core.market_cache import MarketCache, ResourceValue
from core.market_quotes import get_market_quotes
from core.tdx_provider import fetch_tdx_contracts, fetch_tdx_quote
from core.tdx_provider import provider_status as tdx_provider_status
from core.tq_provider import fetch_tq_contracts, fetch_tq_quote, provider_status, tq_symbol

router = APIRouter(prefix='/api')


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


def get_all_stock_info():
    try:
        # 获取A股股票列表 (代码, 名称)
        df = ak.stock_info_a_code_name()
        return df
    except Exception as e:
        print(f"Error fetching stock list from AkShare: {e}")
        return None


def _build_symbols(market_type):
    if market_type == 'futures':
        futures_list = []
        for code, multiplier in FUTURES_MULTIPLIERS.items():
            name = FUTURES_NAMES.get(code, code)
            futures_list.append({
                "code": f"{code}0",  # Main contract convention
                "name": f"{code} ({name})",
                "multiplier": multiplier
            })
        return {"futures": futures_list}
    elif market_type == 'stock':
        stocks_list = []

        # Indices are hardcoded because stock_info_a_code_name does not include them.
        indices = [
            {"code": "sh000001", "name": "上证指数", "multiplier": 1},
            {"code": "sz399001", "name": "深证成指", "multiplier": 1},
            {"code": "sh000300", "name": "沪深300", "multiplier": 1},
            {"code": "sh000905", "name": "中证500", "multiplier": 1},
            {"code": "sh000852", "name": "中证1000", "multiplier": 1},
            {"code": "sz399006", "name": "创业板指", "multiplier": 1},
        ]
        stocks_list.extend(indices)

        df = get_all_stock_info()

        if df is not None and not df.empty:
            for row in df.to_dict('records'):
                code = str(row['code'])
                name = row['name']

                full_code = code
                if len(code) == 6:
                    if code.startswith('6'):
                        full_code = f"sh{code}"
                    elif code.startswith('0') or code.startswith('3'):
                        full_code = f"sz{code}"
                    elif code.startswith('4') or code.startswith('8') or code.startswith('9'):
                        full_code = f"bj{code}"

                stocks_list.append({
                    "code": full_code,
                    "name": name,
                    "multiplier": 100  # Default stock multiplier
                })
        else:
            # Fallback to hardcoded list if network fails
            stocks_list.extend([
                {"code": "sh600519", "name": "贵州茅台", "multiplier": 100},
                {"code": "sz000858", "name": "五粮液", "multiplier": 100},
                {"code": "sh600036", "name": "招商银行", "multiplier": 100},
                {"code": "sz002594", "name": "比亚迪", "multiplier": 100},
                {"code": "sh601318", "name": "中国平安", "multiplier": 100},
                {"code": "sz300750", "name": "宁德时代", "multiplier": 100},
                {"code": "sh600030", "name": "中信证券", "multiplier": 100}
            ])

        result = {"stocks": stocks_list}
        return result if df is not None and not df.empty else ResourceValue(result, ttl=60, fallback=True)
    else:
        return {"error": "Invalid market_type"}


@router.get('/symbols')
def get_symbols(market_type: str = 'futures'):
    if market_type not in ('futures', 'stock'):
        return {"error": "Invalid market_type"}
    cache_key = 'symbols:v3:futures' if market_type == 'futures' else 'symbols:v1:stock'
    return MarketCache().resource(cache_key, lambda: _build_symbols(market_type),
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
                print(f"Quote EastMoney failed, trying Sina: {e}")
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
