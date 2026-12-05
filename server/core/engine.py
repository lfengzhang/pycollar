import backtrader as bt
import pandas as pd
import numpy as np
import datetime
import logging
from time import perf_counter
from .data_loader import fetch_data
from . import strategy
from .parameters import execution_options, filter_strategy_params
from .strategy_logging import make_logging_strategy
from .result_window import result_window, timestamp
from .constants import DEFAULT_INITIAL_CASH, FUTURES_MULTIPLIERS, get_multiplier
from .contract_backtest import contract_scope
from .execution_delay import SignalDelayBroker, execution_delay_params
from .symbol_scan import ScanBroker
from .backtest_market import InsufficientMarketHistory, prepare_market
from .chart_indicators import build_kline_payload
from .market_worker import market_worker_session
from .accounting import (configure_accounting, closed_trade_stats, equity_statistics,
                         AccountEquity, METRICS_VERSION)

logger = logging.getLogger(__name__)


def clean_data(value):
    if isinstance(value, (float, np.floating)):
        return float(value) if np.isfinite(value) else None
    if isinstance(value, dict):
        return {key: clean_data(item) for key, item in value.items()}
    if isinstance(value, list):
        return [clean_data(item) for item in value]
    if isinstance(value, (np.int64, np.int32)):
        return int(value)
    return value


class StrategyData(bt.feeds.PandasData):
    lines = ('ma_fast', 'ma_slow',)
    params = (
        ('ma_fast', 'ma_fast'),
        ('ma_slow', 'ma_slow'),
    )

class DailyMACDStrategyData(StrategyData):
    lines = ('daily_dif', 'daily_dea',)
    params = (('daily_dif', 'daily_dif'), ('daily_dea', 'daily_dea'))


class BacktestEngine:
    def __init__(self, batch_market=None):
        self.batch_market = batch_market

    def _fetch_market(self, **request):
        started = perf_counter()
        if self.batch_market is not None:
            frame = self.batch_market.fetch(fetch_data, **request)
        else:
            frame = fetch_data(**request)
        if logger.isEnabledFor(logging.DEBUG) and frame is not None:
            info = frame.attrs.get('data_info', {})
            logger.debug('Market data %s %s cache=%s downloaded_bars=%s total_ms=%.0f',
                         request['data_provider'], request['period'], info.get('cache_status', 'bypass'),
                         info.get('cache_downloaded_bars'), (perf_counter() - started) * 1000)
        return frame

    @staticmethod
    def _analysis_bar_limit(period, strategy_params, StrategyClass=None, scan_window=None):
        """Keep enough recent bars for MA144/55/20 warmup plus ~1 year of context."""
        required = 145
        history_requirement = getattr(StrategyClass, 'required_bars', None)
        if callable(history_requirement):
            try:
                required = max(required, int(history_requirement(strategy_params)))
            except (ValueError, TypeError):
                pass
        for key in ('slow_period', 'exit_period', 'ma_period', 'dkx_period'):
            try:
                required = max(required, int(strategy_params.get(key, 0)) + 1)
            except (ValueError, TypeError):
                pass
        base = 220 if period == 'weekly' else 450 if period == 'daily' else 1500
        return min(10000, max(base, required + (scan_window or 0) + 120))

    def _filter_params(self, StrategyClass, params):
        return filter_strategy_params(StrategyClass, params)

    def _setup_run(self, *, symbol, period, strategy_params, initial_cash, start_date, end_date,
                   strategy_name, market_type, data_provider, data_source, contract_month,
                   contract_end_date):
        """Validate the request and resolve the contract window, cash and strategy class."""
        params = strategy_params.copy()
        contract_info = None
        if contract_month:
            contract_info = contract_scope(symbol, contract_month, market_type, data_provider, data_source,
                                           end_date=contract_end_date)
            symbol, start_date, end_date = (contract_info[key] for key in ('symbol', 'start_date', 'end_date'))
        initial_cash = float(initial_cash)
        if not np.isfinite(initial_cash) or initial_cash <= 0:
            raise ValueError('初始资金必须为大于 0 的有限数字')
        delay_params = execution_delay_params(params)
        start = timestamp(start_date, '开始日期') if start_date else None
        end = timestamp(end_date, '结束日期') if end_date else None
        if start is not None and end is not None and start > end:
            raise ValueError('开始日期不能晚于结束日期')

        # Strategy classes stay stable across concurrent requests; reload via service restart.
        StrategyClass = getattr(strategy, strategy_name, None)
        if StrategyClass is None:
            raise ValueError(f"未在代码中找到策略类 '{strategy_name}'。")
        use_quarter_protection = getattr(StrategyClass, 'intrabar_breakeven', False)
        try:
            options = execution_options(params)
            if options['optimal_entry']:
                raise ValueError('开仓最优模式已停用：收盘确认的信号按后续 K 线撮合')
            if market_type == 'futures' and symbol.upper().rstrip('0123456789') in FUTURES_MULTIPLIERS:
                params['contract_multiplier'] = get_multiplier(symbol)
            params = {**dict(StrategyClass.params._getitems()),
                      **self._filter_params(StrategyClass, params)}
            if use_quarter_protection and (period != '60' or market_type != 'futures'):
                raise ValueError('S1-BE 仅支持期货60分钟周期，自动使用15分钟行情合成')
        except (ValueError, TypeError) as error:
            raise ValueError(f'策略参数无效: {error}') from error
        return {
            'symbol': symbol, 'period': period, 'strategy_params': params,
            'initial_cash': initial_cash, 'start_date': start_date, 'end_date': end_date,
            'start': start, 'end': end, 'delay_params': delay_params,
            'strategy_name': strategy_name, 'market_type': market_type,
            'data_provider': data_provider, 'data_source': data_source,
            'contract_info': contract_info, 'StrategyClass': StrategyClass,
            'options': options, 'use_quarter_protection': use_quarter_protection,
        }

    def _prepare_market(self, setup, *, as_of, history_start, max_history_bars, synthesize_60,
                        daily_history_start):
        history_requirement = getattr(setup['StrategyClass'], 'required_bars', None)
        return prepare_market(
            self._fetch_market, symbol=setup['symbol'], period=setup['period'],
            market_type=setup['market_type'], data_provider=setup['data_provider'],
            data_source=setup['data_source'], start_date=setup['start_date'],
            end_date=setup['end_date'], start=setup['start'], end=setup['end'],
            contract_info=setup['contract_info'], params=setup['strategy_params'],
            required_bars=history_requirement(setup['strategy_params']) if callable(history_requirement) else None,
            as_of=as_of, history_start=history_start, max_history_bars=max_history_bars,
            synthesize_60=synthesize_60, use_daily_macd=setup['strategy_name'] == 'MA20MA60DailyMACDStrategy',
            daily_history_start=daily_history_start,
            use_quarter_protection=setup['use_quarter_protection'],
        )

    @staticmethod
    def _timeframe(period):
        if period == 'weekly':
            return bt.TimeFrame.Weeks, 1
        if period == 'daily':
            return bt.TimeFrame.Days, 1
        return bt.TimeFrame.Minutes, int(period)

    def _build_data_feed(self, df_raw, period, prepared, strategy_params, strategy_name):
        """Attach chart moving averages and wrap the frame in the strategy data feed."""
        timeframe, compression = self._timeframe(period)
        if 'OpenInterest' not in df_raw.columns and 'hold' in df_raw.columns:
            df_raw.rename(columns={'hold': 'OpenInterest'}, inplace=True)

        # 预计算策略所需的 MA 数据 (支持 min_periods=1 以消除预热期)
        fast_p = 20
        slow_p = 55
        if 'fast_period' in strategy_params:
            fast_p = int(strategy_params['fast_period'])
        elif strategy_name == 'TrendFollowingStrategy':
            fast_p = 10
        if 'slow_period' in strategy_params:
            slow_p = int(strategy_params['slow_period'])
        elif strategy_name == 'TrendFollowingStrategy':
            slow_p = 30

        if 'Close' in df_raw.columns:
            df_raw['ma_fast'] = df_raw['Close'].rolling(window=fast_p, min_periods=1).mean()
            df_raw['ma_slow'] = df_raw['Close'].rolling(window=slow_p, min_periods=1).mean()
            # 确保没有 NaN
            df_raw['ma_fast'] = df_raw['ma_fast'].bfill()
            df_raw['ma_slow'] = df_raw['ma_slow'].bfill()

        FeedClass = DailyMACDStrategyData if 'daily_dif' in df_raw else StrategyData
        data = FeedClass(dataname=df_raw, timeframe=timeframe, compression=compression)
        if prepared.execution_quarters is not None:
            data.execution_quarters = prepared.execution_quarters
        return data

    @staticmethod
    def _visible_index(index, start, end):
        visible = index
        if start is not None:
            visible = visible[visible >= start]
        if end is not None:
            visible = visible[visible < end + pd.Timedelta(days=1)]
        return visible

    @staticmethod
    def _data_info(df_raw, visible, data_provider, symbol, data_source, period, contract_month):
        return {**df_raw.attrs.get('data_info', {}), "provider": data_provider,
                "provider_name": {'tqsdk': '天勤 TqSdk 免费版', 'gm': '掘金量化', 'tdx': '通达信直连'}.get(
                    data_provider, '原有行情'),
                "symbol": symbol, "data_source": data_source, "period": period,
                "contract_month": contract_month, "bars": len(visible),
                "start": str(visible.min()), "end": str(visible.max())}

    @staticmethod
    def _position_state(df_raw, strat):
        last_price = float(df_raw['Close'].iloc[-1])
        position = strat.position
        return last_price, {
            'size': float(position.size),
            'direction': '多' if position.size > 0 else '空' if position.size < 0 else '空仓',
            'price': last_price,
            'entry_price': float(position.price) if position.size else '-',
            'hold_bars': len(strat) - strat.position_entry_bar if position.size and strat.position_entry_bar is not None else 0,
            'profit_points': (last_price - position.price) * (1 if position.size > 0 else -1) if position.size else '-',
        }

    @staticmethod
    def _scan_payload(cerebro, df_raw, visible, strat, strategy_name, filtered_params,
                      execution_info, data_info, scan_window):
        first_bar = max(len(df_raw) - len(visible) + 1, strat._minperiod)
        available = max(0, len(df_raw) - first_bar + 1)
        signals = cerebro.broker.scan_events(df_raw.index, first_bar, scan_window)
        return {
            'status': 'insufficient_history' if available < scan_window else 'ok',
            'available_bars': available, 'raw_signals': signals,
            'current_price': float(df_raw['Close'].iloc[-1]),
            'strategy_info': {'name': strategy_name, 'params': filtered_params},
            'execution_info': execution_info, 'data_info': data_info,
        }

    def _build_payload(self, *, cerebro, strat, commission, setup, df_raw, strategy_info, filtered_params,
                       contract_info, execution_info, data_info, position_state,
                       final_logs, final_trades, final_equity_curve, kline_data, period):
        trade_analysis = strat.analyzers.trades.get_analysis()
        settlements = strat.closed_trade_stats
        total_trades = len(settlements)
        won_trades = sum(item['net_profit'] > 1e-9 for item in settlements)
        lost_trades = sum(item['net_profit'] < -1e-9 for item in settlements)
        flat_trades = total_trades - won_trades - lost_trades

        max_capital_usage = getattr(strat, 'max_capital_usage', 0.0)
        max_profit_points = getattr(strat, 'max_profit_points', 0.0)
        max_loss_points = getattr(strat, 'max_loss_points', 0.0)
        used_size = getattr(strat, 'max_pos_size', 0)
        # 一手最终赚钱数 (每手净利润)，按累计 (PnL/Size) 统计以兼容加仓
        one_hand_net_profit = getattr(strat, 'accum_profit_per_hand', 0.0)
        # Sum closed trades' net returns on entry margin (full funds for stocks).
        # This is a per-hand measure, not account return or compounded return.
        one_hand_profit_pct = getattr(strat, 'accum_profit_pct', 0.0) * 100.0
        initial_cash = setup['initial_cash']
        market_type = setup['market_type']
        strategy_params = setup['strategy_params']
        equity_stats = equity_statistics(final_equity_curve, initial_cash, period, market_type)

        return {
            "risk_reward_trades": getattr(strat, 'risk_reward_trades', []),
            "status": "success",
            "contract_info": contract_info,
            "strategy_info": strategy_info,
            "execution_info": execution_info,
            "pending_orders": [{"date": df_raw.index[-1].strftime('%Y-%m-%d %H:%M:%S'),
                                "type": "buy" if order.isbuy() else "sell",
                                "size": float(order.created.size)}
                               for order in strat.broker.orders if order.alive() and order.exectype == bt.Order.Market],
            "position_state": position_state,
            "data_info": data_info,
            "equity_curve": final_equity_curve,
            "kline_data": kline_data,
            "trades": final_trades,
            "metrics": {
                "calculation_version": METRICS_VERSION,
                "commission_rate": commission.p.commission,
                "commission_per_lot": commission.p.commission_per_lot,
                "slippage_rate": cerebro.broker.p.slip_perc,
                "contract_multiplier": commission.p.mult,
                "accounting_model": 'entry_margin_mark_to_market' if market_type == 'futures' else 'stock_lots',
                "initial_cash": initial_cash,
                "final_value": cerebro.broker.getvalue(),
                "net_profit": cerebro.broker.getvalue() - initial_cash,
                "return_rate": (cerebro.broker.getvalue() / initial_cash - 1) * 100,
                "sharpe_ratio": equity_stats['sharpe_ratio'],
                "max_drawdown": equity_stats['max_drawdown'],
                "total_trades": total_trades,
                "win_rate": (won_trades / total_trades * 100) if total_trades > 0 else 0,
                "won_trades": won_trades,
                "lost_trades": lost_trades,
                "flat_trades": flat_trades,
                "open_trades": trade_analysis.get('total', {}).get('open', 0),
                "total_commission": strat.total_commission,
                "realized_net_profit": sum(item['net_profit'] for item in settlements),
                "used_size": used_size,
                "max_capital_usage": max_capital_usage * 100,
                "one_hand_net_profit": one_hand_net_profit,
                "max_profit_points": max_profit_points,
                "max_loss_points": max_loss_points,
                "one_hand_profit_pct": one_hand_profit_pct,
                "one_hand_return_basis": 'entry_margin' if market_type == 'futures' else 'entry_notional',
                "one_hand_margin_rate": strategy_params.get('margin_rate', 0.1) if market_type == 'futures' else 1.0
            },
            "logs": final_logs
        }

    def run(self, symbol, period, strategy_params, initial_cash=DEFAULT_INITIAL_CASH, start_date=None, end_date=None, strategy_name='TrendFollowingStrategy', market_type='futures', data_source='main', data_provider='akshare', as_of=None, history_start=None, contract_month=None, daily_history_start=None, synthesize_60=False, scan_window=None, max_history_bars=None, contract_end_date=None, *, position_only=False):
        try:
            setup = self._setup_run(
                symbol=symbol, period=period, strategy_params=strategy_params,
                initial_cash=initial_cash, start_date=start_date, end_date=end_date,
                strategy_name=strategy_name, market_type=market_type,
                data_provider=data_provider, data_source=data_source,
                contract_month=contract_month, contract_end_date=contract_end_date,
            )
        except (ValueError, TypeError) as error:
            return {"error": str(error)}

        StrategyClass = setup['StrategyClass']
        strategy_params = setup['strategy_params']
        LoggingStrategy = make_logging_strategy(StrategyClass, setup['start_date'], market_type)

        cerebro = bt.Cerebro()
        broker_class = ScanBroker if scan_window is not None else SignalDelayBroker
        cerebro.setbroker(broker_class(**setup['delay_params']))
        try:
            commission = configure_accounting(cerebro.broker, strategy_params, market_type)
        except (ValueError, TypeError) as error:
            return {"error": str(error)}

        strategy_params.update(start_date=setup['start_date'], end_date=setup['end_date'])
        try:
            prepared = self._prepare_market(
                setup, as_of=as_of, history_start=history_start,
                max_history_bars=max_history_bars, synthesize_60=synthesize_60,
                daily_history_start=daily_history_start,
            )
        except InsufficientMarketHistory as error:
            return {'error': str(error), **({'status': 'insufficient_history'} if scan_window is not None else {})}
        except ValueError as error:
            return {'error': str(error)}
        except Exception:
            logger.exception("Market data preparation failed")
            return {'error': '数据获取失败，请稍后重试或查看后端日志'}
        df_raw, data_warning = prepared.bars, prepared.warning

        cerebro.adddata(self._build_data_feed(df_raw, period, prepared, strategy_params, strategy_name))

        # Retain the same multiplier used by broker accounting and statistics.
        if 'contract_multiplier' in strategy_params:
            strategy_params['contract_multiplier'] = float(strategy_params['contract_multiplier'])
        filtered_params = self._filter_params(StrategyClass, strategy_params)
        cerebro.addstrategy(LoggingStrategy, **filtered_params)
        cerebro.broker.setcash(setup['initial_cash'])

        if scan_window is None and not position_only:
            cerebro.addanalyzer(AccountEquity, _name='account_equity')
            cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name='trades')

        results = cerebro.run(tradehistory=True, runonce=not strategy_params.get('disable_auto_close', False))
        if not results:
            return {"error": "回测未产生结果"}
        strat = results[0]

        execution_info = {"history_start": str(df_raw.index.min()), **setup['options']}
        visible = self._visible_index(df_raw.index, setup['start'], setup['end'])
        data_info = self._data_info(df_raw, visible, data_provider, setup['symbol'], data_source,
                                    period, contract_month)

        if scan_window is not None:
            return self._scan_payload(cerebro, df_raw, visible, strat, strategy_name, filtered_params,
                                      execution_info, data_info, scan_window)

        _, position_state = self._position_state(df_raw, strat)
        strategy_info = {'name': strategy_name, 'params': filtered_params}
        if position_only:
            return clean_data({'position_state': position_state, 'strategy_info': strategy_info,
                               'execution_info': execution_info, 'data_info': data_info})

        # 如果有数据警告，插入到日志头部
        if data_warning:
            strat.logs.insert(0, data_warning)

        # Use actual broker values and bar timestamps. Compounding TimeReturn
        # observations can drift, divide by zero after insolvency, and stamp
        # weekly observations outside the user's visible end-date window.
        equity_curve = strat.analyzers.account_equity.get_analysis()

        df_kline = df_raw.copy().loc[visible]
        if not isinstance(df_kline.index, pd.DatetimeIndex):
            # 尝试将索引转换为 datetime，或者使用 date 列
            if 'date' in df_kline.columns:
                df_kline['date'] = pd.to_datetime(df_kline['date'])
                df_kline.set_index('date', inplace=True)

        # 结果过滤 (确保返回给前端的数据严格在 start_date ~ end_date 范围内)
        try:
            final_logs, final_trades, final_equity_curve = result_window(
                strat.logs, strat.trades_history, equity_curve, setup['start_date'], setup['end_date'],
                setup['initial_cash'])
        except ValueError as error:
            logger.exception('Invalid generated backtest events')
            return {'error': str(error)}

        kline_data = build_kline_payload(df_raw, df_kline, strat, strategy_name, strategy_params, final_logs)

        raw_result = self._build_payload(
            cerebro=cerebro, strat=strat, commission=commission, setup=setup, df_raw=df_raw,
            strategy_info=strategy_info, filtered_params=filtered_params,
            contract_info=setup['contract_info'], execution_info=execution_info,
            data_info=data_info, position_state=position_state,
            final_logs=final_logs, final_trades=final_trades, final_equity_curve=final_equity_curve,
            kline_data=kline_data, period=period,
        )
        return clean_data(raw_result)

    def analyze_detail(self, symbol, period, strategy_params, strategy_name='TrendFollowingStrategy',
                       market_type='futures', data_provider='akshare', data_source='main',
                       start_date=None, as_of=None, history_start=None, daily_history_start=None, synthesize_60=False,
                       scan_window=None, *, position_only=False):
        """Use the backtest executor without liquidating a live strategy at the data boundary."""
        params = strategy_params.copy()
        params['disable_auto_close'] = True
        params.setdefault('print_log', False)
        params.setdefault('contract_multiplier', get_multiplier(symbol) if market_type == 'futures' else 1)
        if start_date is None and data_provider not in ('tqsdk', 'gm', 'tdx'):
            days = 1095 if period == 'weekly' else 365
            if scan_window is not None:
                days = max(days, scan_window * (7 if period == 'weekly' else 2))
            start_date = (datetime.datetime.now() - datetime.timedelta(days=days)).strftime('%Y-%m-%d')
        max_bars = None
        if start_date is None and history_start is None and as_of is None:
            StrategyClass = getattr(strategy, strategy_name, None)
            max_bars = self._analysis_bar_limit(period, params, StrategyClass, scan_window)
        result = self.run(symbol=symbol, period=period, strategy_params=params,
                          initial_cash=10000000.0, start_date=start_date,
                          strategy_name=strategy_name, market_type=market_type,
                          data_provider=data_provider, data_source=data_source, as_of=as_of, history_start=history_start,
                          daily_history_start=daily_history_start, synthesize_60=synthesize_60,
                          position_only=position_only,
                          **({'scan_window': scan_window} if scan_window is not None else {}),
                          **({'max_history_bars': max_bars} if max_bars is not None else {}))
        if 'error' not in result:
            result['analysis_request'] = {
                'symbol': symbol, 'period': period, 'market_type': market_type,
                'strategy_name': strategy_name, 'strategy_params': {
                    **result['strategy_info']['params'], **execution_delay_params(params), **execution_options(params)},
                'data_provider': data_provider, 'data_source': data_source, 'synthesize_60': synthesize_60,
                'start_date': start_date, 'as_of': result['data_info']['end'],
                'history_start': result['execution_info']['history_start'],
                **({'daily_history_start': result['data_info']['daily_macd_history_start']} if result['data_info'].get('daily_macd_history_start') else {}),
            }
        return result

    @market_worker_session()
    def analyze_batch(self, symbols, period, strategy_params, strategy_name='TrendFollowingStrategy',
                      market_type='futures', data_provider='akshare', data_source='main', synthesize_60=False):
        results = []
        for symbol in symbols:
            try:
                detail = self.analyze_detail(symbol, period, strategy_params,
                                             strategy_name, market_type, data_provider, data_source,
                                             synthesize_60=synthesize_60, position_only=True)
                if 'error' in detail:
                    raise ValueError(detail['error'])
                results.append({
                    'symbol': symbol, **detail['position_state'],
                    'data_info': detail['data_info'], 'analysis_request': detail['analysis_request'],
                })
            except ValueError as error:
                results.append({'symbol': symbol, 'error': str(error), 'price': 0,
                                'direction': 'Error', 'entry_price': '-', 'profit_points': '-'})
            except Exception:
                logger.exception('Strategy analysis failed for %s', symbol)
                results.append({'symbol': symbol, 'error': '策略分析失败，请查看后端日志', 'price': 0,
                                'direction': 'Error', 'entry_price': '-', 'profit_points': '-'})
        return results

    @market_worker_session()
    def scan_signals(self, symbols, period, scan_window, strategy_params, strategy_name='TrendFollowingStrategy',
                     market_type='futures', data_provider='akshare', data_source='main', synthesize_60=False):
        results = []
        for symbol in dict.fromkeys(symbols):
            try:
                result = self.analyze_detail(
                    symbol, period, strategy_params, strategy_name, market_type, data_provider, data_source,
                    synthesize_60=synthesize_60, scan_window=scan_window,
                )
                if 'error' in result:
                    results.append({'symbol': symbol, 'status': result.get('status', 'error'), 'error': result['error']})
                else:
                    results.append({'symbol': symbol, **{key: result[key] for key in (
                        'status', 'available_bars', 'raw_signals', 'current_price', 'data_info', 'analysis_request',
                    )}})
            except Exception:
                logger.exception("Signal scan failed for %s", symbol)
                results.append({'symbol': symbol, 'status': 'error', 'error': '信号扫描失败，请检查参数或查看后端日志'})
        return results
