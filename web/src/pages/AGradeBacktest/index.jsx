import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  Alert,
  Button,
  Card,
  DatePicker,
  Empty,
  Form,
  Input,
  InputNumber,
  Segmented,
  Select,
  Space,
  Switch,
  Table,
  Tabs,
  Tag,
  message,
} from 'antd';
import {
  LeftOutlined,
  PlayCircleOutlined,
  RightOutlined,
  TrophyOutlined,
  ZoomOutOutlined,
} from '@ant-design/icons';
import dayjs from 'dayjs';
import axios from '../../utils/api.js';
import { backtestErrorMessage } from '../../utils/backtestTask.js';
import { contractWindow, filterContractMonthOptions } from '../../utils/contractBacktest';
import { useContractCatalog } from '../../hooks/useContractCatalog';
import { useDataProviders } from '../../hooks/useDataProviders';
import { DEFAULT_FIXED_LOTS, DEFAULT_INITIAL_CASH } from '../../utils/tradingDefaults';
import { useBacktest } from '../../context/BacktestContext';
import { useTheme } from '../../context/ThemeContext';
import { getChartPalette } from '../../utils/chartTheme';
import ThemedChart from '../../components/ThemedChart';
import ContractMonthLabel from '../../components/ContractMonthLabel';
import { dailyCandleOption, hourlyCandleOption } from './candleCharts';
import DecisionAudit from './DecisionAudit';
import { OpenTradeValuation, TradeInspector, TradeTags } from './inspector';
import {
  FINANCIAL_PRODUCTS, PROVIDERS, QUICK_PRESETS,
  formatValue, returnTone, signedValue, tradeReason,
} from './agradeFormat';
import './AGradeBacktest.css';

const { RangePicker } = DatePicker;

export default function AGradeBacktestPage() {
  const { isDark } = useTheme();
  const palette = useMemo(() => getChartPalette(isDark), [isDark]);
  const [form] = Form.useForm();
  const { only159Contracts } = useBacktest();
  const product = Form.useWatch('product', form);
  const provider = Form.useWatch('data_provider', form) || 'tqsdk';
  const providers = useDataProviders();
  const gmSupported = providers.gm?.supported !== false;
  const providerOptions = useMemo(() => PROVIDERS.map(item =>
    item.value === 'gm' && !gmSupported
      ? { ...item, label: '掘金量化（仅 Windows）', disabled: true }
      : item), [gmSupported]);
  const warnedGm = useRef(false);
  useEffect(() => {
    if (gmSupported !== false || provider !== 'gm') return;
    form.setFieldValue('data_provider', 'tqsdk');
    if (!warnedGm.current) {
      warnedGm.current = true;
      message.warning('掘金量化仅支持 Windows，已切换为天勤行情');
    }
  }, [gmSupported, provider, form]);
  const catalog = useContractCatalog(product, provider);

  const [futuresList, setFuturesList] = useState([]);
  const [loading, setLoading] = useState(false);
  const activeRequest = useRef(null);
  const [error, setError] = useState('');
  const [result, setResult] = useState(null);
  const [activeTab, setActiveTab] = useState('chart');
  const workspaceRef = useRef(null);
  const [selectedTradeId, setSelectedTradeId] = useState(null);
  const [dailyTrack, setDailyTrack] = useState('contract');

  useEffect(() => {
    const controller = new AbortController();
    axios
      .get('/api/symbols?market_type=futures', { signal: controller.signal })
      .then(({ data }) => {
        if (controller.signal.aborted) return;
        setFuturesList((data?.futures || []).filter((item) => !FINANCIAL_PRODUCTS.has(item.code)));
      })
      .catch(() => {});
    return () => { controller.abort(); activeRequest.current?.abort(); };
  }, []);

  const runBacktest = async (values) => {
    if (activeRequest.current) return;
    const range = values.date_range || [dayjs().startOf('year'), dayjs()];
    const [start_date, end_date] = range.map((date) => date.format('YYYY-MM-DD'));
    let macroCalendar = null;
    if (values.macro_calendar?.trim()) {
      try {
        macroCalendar = JSON.parse(values.macro_calendar);
      } catch {
        setError('宏观日历须填写有效的 JSON。');
        return;
      }
    }

    const controller = new AbortController();
    activeRequest.current = controller;
    setLoading(true);
    setError('');
    try {
      const payload = {
        symbol: values.product,
        contract_month: values.contract_month,
        start_date,
        end_date,
        data_provider: values.data_provider,
        initial_cash: values.initial_cash,
        planned_lots: values.planned_lots,
        scale_in: values.scale_in === true,
        macro_calendar: macroCalendar,
      };
      const { data } = await axios.post('/api/a-grade/keep-simple-v2', payload, { signal: controller.signal });
      if (controller.signal.aborted) return;
      setResult(data);
      setDailyTrack('contract');
      setSelectedTradeId(data?.trades?.length ? data.trades[0].id : null);
      message.success(`回测完成，${data.symbol} 已平仓 ${data.summary.trades} 笔`);
    } catch (err) {
      if (controller.signal.aborted) return;
      const detail = err.response?.data?.detail;
      setError(typeof detail === 'string' || Array.isArray(detail) ? backtestErrorMessage(err) : 'Keep Simple v2.0 回测失败，请检查回测配置后重试。');
    } finally {
      if (activeRequest.current === controller) activeRequest.current = null;
      if (!controller.signal.aborted) setLoading(false);
    }
  };

  const applyPreset = (preset) => {
    if (form.getFieldValue('product') !== preset.product) {
      form.setFieldsValue({ product: preset.product, contract_month: undefined });
    }
  };

  const chooseContract = month => {
    const { start_date, end_date } = contractWindow(month);
    const today = dayjs().format('YYYY-MM-DD');
    form.setFieldValue('date_range', [dayjs(start_date), dayjs(today < end_date && today >= start_date ? today : end_date)]);
  };

  const selectedTrade = useMemo(() => {
    if (!result?.trades?.length || selectedTradeId == null) return null;
    return result.trades.find((t) => t.id === selectedTradeId) || null;
  }, [result, selectedTradeId]);

  const stepSelectedTrade = (delta) => {
    if (!result?.trades?.length) return;
    if (!selectedTrade) {
      setSelectedTradeId(result.trades[0].id);
      return;
    }
    const idx = result.trades.findIndex((t) => t.id === selectedTrade.id);
    const nextIdx = (idx + delta + result.trades.length) % result.trades.length;
    setSelectedTradeId(result.trades[nextIdx].id);
  };

  const dailySeries = dailyTrack === 'weighted' ? result?.weighted_daily_kline : result?.daily_kline;
  const dailyOption = useMemo(() => dailyCandleOption(dailySeries, result?.kline, selectedTrade, palette),
    [dailySeries, result, selectedTrade, palette]);
  const hourlyOption = useMemo(() => hourlyCandleOption(result?.kline, result?.trades || [], selectedTrade, palette),
    [result, selectedTrade, palette]);

  const equityOption = useMemo(() => {
    const eq = result?.equity_curve || [];
    if (!eq.length) {
      return { title: { text: '暂无交易曲线', left: 'center', top: 'center' } };
    }
    return {
      animation: false,
      legend: { top: 4 },
      tooltip: { trigger: 'axis' },
      grid: { left: 48, right: 20, top: 34, bottom: 26 },
      xAxis: { type: 'category', data: eq.map((x) => `#${x.id} ${x.date.slice(5, 10)}`), axisLabel: { fontSize: 10 } },
      yAxis: { type: 'value', axisLabel: { formatter: '{value}R', fontSize: 10 } },
      series: [
        {
          name: '单笔 R',
          type: 'bar',
          barMaxWidth: 24,
          data: eq.map((x) => ({
            value: x.r_mult,
            itemStyle: {
              color: x.r_mult > 0 ? palette.up : x.r_mult < 0 ? palette.down : '#94a3b8',
              opacity: x.score >= 5 ? 0.55 : 0.25,
            },
          })),
        },
        {
          name: '等权累计 R',
          type: 'line',
          step: 'end',
          data: eq.map((x) => x.cum_r),
          lineStyle: { width: 2, color: '#38bdf8', type: 'dashed' },
          itemStyle: { color: '#38bdf8' },
        },
        {
          name: '仓位加权 R',
          type: 'line',
          step: 'end',
          data: eq.map((x) => x.weighted_cum_r),
          lineStyle: { width: 2.5, color: '#f59e0b' },
          itemStyle: { color: '#f59e0b' },
        },
      ],
    };
  }, [result, palette]);

  const openTrade = (id) => {
    setSelectedTradeId(id);
    setActiveTab('chart');
    workspaceRef.current?.scrollIntoView({ block: 'start' });
  };

  const columns = [
    {
      title: '交易',
      dataIndex: 'id',
      width: 75,
      fixed: 'left',
      rowScope: 'row',
      render: (id) => <Button className="ag-row-link" type="link" size="small" aria-label={`在 K 线图中查看交易 ${id}`}
        onClick={(event) => { event.stopPropagation(); openTrade(id); }}>#{id}</Button>,
    },
    { title: '进场时间', dataIndex: 'entry_time', width: 155 },
    { title: '方向 / 评级', key: 'direction', width: 106, render: (_, trade) => <TradeTags trade={trade} /> },
    {
      title: '出场或估值',
      key: 'exit',
      width: 190,
      render: (_, trade) => <>
        {trade.exit_time?.replace(' (持仓中)', '') || '—'} <strong>{formatValue(trade.exit_price)}</strong>
      </>,
    },
    {
      title: '结果',
      dataIndex: 'reason',
      width: 120,
      render: (reason) => {
        const meta = tradeReason(reason);
        return <Tag color={meta.color}>{meta.text}</Tag>;
      },
    },
    {
      title: '已平仓收益 / 期末估值',
      key: 'pnl',
      width: 170,
      render: (_, trade) => <div className="ag-row-return">
        <strong className={returnTone(trade.r_mult)}>{signedValue(trade.r_mult, 'R')}</strong>
        <small>{trade.reason === 'OPEN' && '估值 · '}{signedValue(trade.pnl_pts, ' 点')} · {formatValue(trade.position_weight)}x 仓位</small>
      </div>,
    },
  ];

  const summary = result?.summary;
  const openTradeAtEnd = result?.trades?.find((trade) => trade.reason === 'OPEN');
  const hasClosedTrades = Boolean(summary?.trades);
  const metrics = summary ? [
    ['平仓笔数', formatValue(summary.trades, 0), `A ${summary.a_count} 笔 · B ${summary.b_count} 笔`],
    ['分仓加权收益', signedValue(summary.active_weighted_r, 'R'),
      '以初始手数占计划手数计权',
      returnTone(summary.active_weighted_r)],
    ['等权累计收益', signedValue(summary.equal_r, 'R'),
      `A ${signedValue(summary.a_r, 'R')} · B ${signedValue(summary.b_r, 'R')}`, returnTone(summary.equal_r)],
    ['等权累计点数', signedValue(summary.points, ' 点'),
      `Profit Factor ${summary.profit_factor === 'inf' ? '∞' : formatValue(summary.profit_factor)}`, returnTone(summary.points)],
    ['已平仓盈亏', signedValue(summary.pnl_cash, ' 元'), `已实现后资金 ${formatValue(summary.final_equity)} 元`, returnTone(summary.pnl_cash)],
    ['已平仓胜率', hasClosedTrades ? `${formatValue(summary.win_rate_pct, 2)}%` : '—',
      `${summary.wins} 盈 · ${summary.breakevens} 平 · ${summary.losses} 亏${hasClosedTrades ? ` · 非亏率 ${formatValue(summary.non_loss_rate_pct, 2)}%` : ''}`],
  ] : [];
  const dates = result?.params;
  const hasTrades = Boolean(result?.trades?.length);
  const replayChartKey = `${result?.symbol}-${dates?.start_date}-${dates?.end_date}-${selectedTradeId ?? 'all'}`;
  const resultTabs = result ? [
    {
      key: 'chart',
      label: 'K 线复盘',
      children: <>
        <div className="ag-chart-toolbar">
          <div>
            <h3>K 线与交易信号</h3>
            <span>{result.data_info.contract_provider_symbol} · 加权 {result.data_info.provider_symbol}</span>
          </div>
          {hasTrades && <Space size={6} wrap>
            <Button size="small" icon={<LeftOutlined />} onClick={() => stepSelectedTrade(-1)}>上一笔</Button>
            <Button size="small" icon={<RightOutlined />} onClick={() => stepSelectedTrade(1)}>下一笔</Button>
            <Button size="small" icon={<ZoomOutOutlined />} disabled={!selectedTrade} onClick={() => setSelectedTradeId(null)}>看全景</Button>
          </Space>}
        </div>
        <div className={`ag-chart-layout${selectedTrade ? ' ag-chart-layout-focused' : ''}`}>
          <div className="ag-chart-stack">
            <section className="ag-chart-plot ag-candle-panel" aria-labelledby="ag-daily-chart-title">
              <div className="ag-candle-heading">
                <div>
                  <h4 id="ag-daily-chart-title">{dailyTrack === 'weighted' ? result.weighted_symbol : result.symbol} 日线</h4>
                  <p>日线双轨核对 · MA144、DKX / MADKX</p>
                </div>
                <Segmented aria-label="日线行情" value={dailyTrack} onChange={setDailyTrack}
                  options={[{ label: '合约', value: 'contract' }, { label: '加权', value: 'weighted' }]}/>
              </div>
              {dailyOption ? <ThemedChart option={dailyOption} height="clamp(280px, 38vh, 380px)" chartKey={`day-${dailyTrack}-${replayChartKey}`}/> :
                <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="该区间暂无可展示的日线"/>}
            </section>
            <section className="ag-chart-plot ag-candle-panel" aria-labelledby="ag-hourly-chart-title">
              <div className="ag-candle-heading">
                <div>
                  <h4 id="ag-hourly-chart-title">{result.symbol} 60 分钟 K 线</h4>
                  <p>按交易时段聚合 15m · MA20、MA55 与 MACD</p>
                </div>
                {hourlyOption && <span>{result.kline.dates.length} 根</span>}
              </div>
              {hourlyOption ? <ThemedChart option={hourlyOption} height="clamp(380px, 51vh, 500px)" chartKey={`hour-${replayChartKey}`}/> :
                <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="该区间暂无可展示的 60 分钟线"/>}
            </section>
          </div>
          <TradeInspector trade={selectedTrade} checks={result.check_labels || {}} redLineLabels={result.red_line_labels}/>
        </div>
      </>,
    },
    {
      key: 'returns',
      label: '收益对比',
      children: <div className="ag-result-pane">
        <h3 id="ag-returns-title">已平仓累计 R</h3>
        {hasClosedTrades ? <figure className="ag-returns-figure">
          <figcaption id="ag-returns-caption">
            等权最大回撤 {formatValue(summary.equal_max_dd_r, 3)}R · 仓位加权最大回撤 {formatValue(summary.weighted_max_dd_r, 3)}R
          </figcaption>
          <div className="ag-chart-plot" role="img" aria-labelledby="ag-returns-title" aria-describedby="ag-returns-caption">
            <ThemedChart option={equityOption} height={360} chartKey={`eq-${result.symbol}-${summary.trades}`}/>
          </div>
        </figure> : <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="该区间暂无完整平仓，未生成累计曲线"/>}
      </div>,
    },
    {
      key: 'trades',
      label: `交易明细${hasTrades ? `（${result.trades.length}）` : ''}`,
      children: <div className="ag-result-pane ag-trade-table">
        <p>点选一笔交易，在 K 线图中查看进出场、止损止盈和六项评分。</p>
        <Table size="small" sticky rowKey="id" columns={columns} dataSource={result.trades || []}
          locale={{ emptyText: '该区间暂无符合条件的交易' }}
          pagination={{ pageSize: 10, hideOnSinglePage: true, showSizeChanger: false }}
          scroll={{ x: 760 }}
          rowClassName={(trade) => trade.id === selectedTradeId ? 'ant-table-row-selected' : ''}
          onRow={(trade) => ({ onClick: () => openTrade(trade.id) })}/>
      </div>,
    },
  ] : [];

  return (
    <div className="ag-backtest">
      <header className="ag-page-header">
        <div className="ag-page-icon" aria-hidden="true"><TrophyOutlined /></div>
        <div>
          <h1>A 级回测报告</h1>
          <p>Keep Simple v2.0 · 加权判方向 · 具体合约撮合</p>
        </div>
      </header>

      <Card className="ag-config-card">
        <Form form={form} layout="vertical" disabled={loading} onFinish={runBacktest}
          initialValues={{
            product: 'JM0',
            data_provider: 'tqsdk',
            date_range: [dayjs().startOf('year'), dayjs()],
            initial_cash: DEFAULT_INITIAL_CASH,
            planned_lots: DEFAULT_FIXED_LOTS,
            scale_in: false,
          }}>
          <div className="ag-config-heading">
            <h2>回测设置</h2>
            <Button type="primary" htmlType="submit" icon={<PlayCircleOutlined aria-hidden="true" />} loading={loading}>
              运行回测
            </Button>
          </div>
          <div className="ag-config-grid">
            <Form.Item name="product" label="加权品种" rules={[{ required: true, message: '请选择加权品种' }]}>
              <Select showSearch optionFilterProp="label" onChange={() => form.setFieldValue('contract_month', undefined)} options={futuresList.length ?
                futuresList.map((item) => ({ value: item.code, label: item.name })) :
                QUICK_PRESETS.map((preset) => ({ value: preset.product, label: preset.label }))}/>
            </Form.Item>
            <Form.Item name="data_provider" label="行情源"><Select options={providerOptions}/></Form.Item>
            <Form.Item name="contract_month" htmlFor={null} label={<ContractMonthLabel label="具体交易合约" />}
              rules={[{ required: true, message: '请选择具体合约' }]}
              extra={catalog.error && <span>{catalog.error}<Button type="link" onClick={catalog.retry}>重试</Button></span>}>
              <Select aria-label="具体交易合约" showSearch optionFilterProp="label"
                options={filterContractMonthOptions(catalog.options, only159Contracts)} loading={catalog.loading}
                onChange={chooseContract} placeholder="选择历史合约" />
            </Form.Item>
            <Form.Item className="ag-date-field" name="date_range" label="回测区间"
              rules={[{ required: true, message: '请选择回测区间' }]}><RangePicker allowClear={false}/></Form.Item>
            <Form.Item name="initial_cash" label="初始资金（元）" rules={[{ required: true }]}><InputNumber min={1} style={{ width: '100%' }}/></Form.Item>
            <Form.Item name="planned_lots" label="满计划手数" rules={[{ required: true }]}><InputNumber min={1} max={100000} precision={0} style={{ width: '100%' }}/></Form.Item>
            <Form.Item name="scale_in" label="A 级半仓先行" valuePropName="checked"
              tooltip="A 级可先开半计划仓。只有回踩确认且移动止损后总账不亏时，才允许加一次仓。">
              <Switch/>
            </Form.Item>
          </div>
          <details>
            <summary>宏观日历（可选）</summary>
            <Form.Item name="macro_calendar" label="历史宏观日历 JSON" extra="时间使用北京时间。提供起止时间和覆盖区间内的事件。缺失覆盖时环境项记 0 分。">
              <Input.TextArea rows={4} placeholder={'{"covered_from":"2026-08-01T00:00:00","covered_to":"2026-12-01T23:59:00","events":[{"time":"2026-09-01T22:00:00","title":"某宏观数据","importance":4,"known_at":"2026-08-20T09:00:00"}]}'} />
            </Form.Item>
          </details>
          <div className="ag-preset-row">
            <span>快速选品种</span>
            {QUICK_PRESETS.map((preset) => <Button key={preset.label} htmlType="button" size="small" disabled={loading} onClick={() => applyPreset(preset)}>
              {preset.label}
            </Button>)}
          </div>
          {error && <Alert className="ag-run-alert" type="error" showIcon message={error}/>}
        </Form>
      </Card>

      {result ? <section className="ag-results" aria-label="回测结果" aria-busy={loading}>
        <div className="ag-results-heading">
          <h2>回测结果 <b>{result.symbol}</b> <small>加权 {result.weighted_symbol}</small></h2>
          <div>
            {dates?.start_date && <span>{dates.start_date} ～ {dates.end_date}</span>}
            <span>模拟保证金率 10% · 未计手续费</span>
            <span>C 级信号 {result.audit_counts?.C || 0} 根</span>
            {loading && <Tag color="processing">新一轮回测进行中</Tag>}
          </div>
        </div>
        <dl className="ag-metrics">
          {metrics.map(([label, value, detail, tone]) => <div key={label} className="ag-metric">
            <dt>{label}</dt><dd className={tone}>{value}</dd><small>{detail}</small>
          </div>)}
        </dl>
        <DecisionAudit result={result} openTrade={openTradeAtEnd}/>
        <OpenTradeValuation trade={openTradeAtEnd}/>
        <div className="ag-workspace" ref={workspaceRef}>
          <Tabs activeKey={activeTab} onChange={setActiveTab} items={resultTabs}/>
        </div>
      </section> : <Card className="ag-empty-card">
        <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description={loading ? '正在加载双轨行情并计算信号…' : '选择品种、具体合约和区间，运行后查看审核与交易明细。'}/>
      </Card>}
    </div>
  );
}
