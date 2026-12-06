"""Futures and stock symbol catalogs for the selector UI."""
import logging

import akshare as ak

from .constants import FUTURES_MULTIPLIERS, FUTURES_NAMES

logger = logging.getLogger(__name__)

STOCK_INDICES = (
    {"code": "sh000001", "name": "上证指数", "multiplier": 1},
    {"code": "sz399001", "name": "深证成指", "multiplier": 1},
    {"code": "sh000300", "name": "沪深300", "multiplier": 1},
    {"code": "sh000905", "name": "中证500", "multiplier": 1},
    {"code": "sh000852", "name": "中证1000", "multiplier": 1},
    {"code": "sz399006", "name": "创业板指", "multiplier": 1},
)

STOCK_FALLBACK = (
    {"code": "sh600519", "name": "贵州茅台", "multiplier": 100},
    {"code": "sz000858", "name": "五粮液", "multiplier": 100},
    {"code": "sh600036", "name": "招商银行", "multiplier": 100},
    {"code": "sz002594", "name": "比亚迪", "multiplier": 100},
    {"code": "sh601318", "name": "中国平安", "multiplier": 100},
    {"code": "sz300750", "name": "宁德时代", "multiplier": 100},
    {"code": "sh600030", "name": "中信证券", "multiplier": 100},
)


def get_all_stock_info():
    try:
        # 获取A股股票列表 (代码, 名称)
        return ak.stock_info_a_code_name()
    except Exception as e:
        logger.warning('Failed to fetch the stock list from AkShare: %s', e)
        return None


def _futures_catalog():
    rows = []
    for code, multiplier in FUTURES_MULTIPLIERS.items():
        name = FUTURES_NAMES.get(code, code)
        rows.append({
            "code": f"{code}0",  # Main contract convention
            "name": f"{code} ({name})",
            "multiplier": multiplier,
        })
    return {"futures": rows}


def _stock_catalog():
    """Return (payload, complete). An incomplete catalog is a short-lived fallback."""
    stocks = list(STOCK_INDICES)
    df = get_all_stock_info()
    if df is not None and not df.empty:
        for row in df.to_dict('records'):
            code = str(row['code'])
            full_code = code
            if len(code) == 6:
                if code.startswith('6'):
                    full_code = f"sh{code}"
                elif code.startswith('0') or code.startswith('3'):
                    full_code = f"sz{code}"
                elif code.startswith('4') or code.startswith('8') or code.startswith('9'):
                    full_code = f"bj{code}"
            stocks.append({"code": full_code, "name": row['name'], "multiplier": 100})
        return {"stocks": stocks}, True
    stocks.extend(STOCK_FALLBACK)
    return {"stocks": stocks}, False


def build_symbol_catalog(market_type):
    """Build the symbol payload and whether it is the complete upstream catalog."""
    if market_type == 'futures':
        return _futures_catalog(), True
    if market_type == 'stock':
        return _stock_catalog()
    return {"error": "Invalid market_type"}, False
