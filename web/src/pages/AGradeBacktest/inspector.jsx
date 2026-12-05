import React from 'react';
import { Space, Tag } from 'antd';
import { CheckCircleFilled, CloseCircleFilled, DownOutlined } from '@ant-design/icons';
import { RedLines, ScenarioPaths } from './DecisionAudit';
import { formatValue, returnTone, signedValue, tradeDirection, tradeReason } from './agradeFormat';

export function OpenTradeValuation({ trade }) {
  if (!trade?.valuation) return null;
  const { remaining_fraction, partial_realized, remaining_unrealized, marked_total } = trade.valuation;
  const rows = [
    ...(remaining_fraction < 1 ? [['已减仓收益', partial_realized]] : []),
    ['剩余仓位浮盈亏', remaining_unrealized],
    ['整笔期末估值', marked_total],
  ];
  return <div className="ag-open-valuation">
    <h3>期末持仓 · #{trade.id} {tradeDirection(trade.direction)} · 剩余 {formatValue(remaining_fraction * 100, 0)}%</h3>
    <dl>
      {rows.map(([label, value]) => <div key={label}>
        <dt>{label}</dt>
        <dd className={returnTone(value.r)}>{signedValue(value.r, 'R')} · {signedValue(value.points, ' 点')}</dd>
      </div>)}
    </dl>
    <p>剩仓按最后一根 K 线收盘价估值，完整平仓后计入上方统计。</p>
  </div>;
}

export function TradeTags({ trade }) {
  return <Space size={4}>
    <Tag color={trade.direction === 'LONG' ? 'red' : 'green'}>{tradeDirection(trade.direction)}</Tag>
    <Tag color={trade.grade === 'A' ? 'gold' : 'blue'}>{trade.grade} · {trade.score}/6</Tag>
  </Space>;
}

export function TradeInspector({ trade, checks, redLineLabels }) {
  if (!trade) return null;
  const details = [
    ['进场', formatValue(trade.entry_price)],
    ['硬止损', formatValue(trade.init_stop)],
    ['保本触发', formatValue(trade.be_price)],
    ['减半触发', formatValue(trade.partial_price)],
    ['1R 风险', `${formatValue(trade.risk_pts)} 点`],
    ['初始仓位', `${trade.lots} 手 · ${formatValue(100 * trade.position_weight)}%`],
    ['计划资金风险', `${formatValue(trade.risk_cash)} 元 · ${formatValue(trade.risk_pct)}%`],
    ['参考日线', trade.daily_date],
    ['加权 MA144', formatValue(trade.weighted_ma144)],
    ['加权总持仓单日变化', signedValue(trade.weighted_oi_pct, '%')],
  ];
  return <aside className="ag-trade-inspector" aria-label="当前交易详情">
    <div className="ag-inspector-heading">
      <h3>交易 #{trade.id}</h3>
      <TradeTags trade={trade} />
    </div>
    <div className="ag-trade-outcome">
      <strong className={returnTone(trade.r_mult)}>{signedValue(trade.r_mult, 'R')}</strong>
      <span>{trade.reason === 'OPEN' ? '期末估值' : tradeReason(trade.reason).text} · 最高 {signedValue(trade.max_r, 'R')}</span>
    </div>
    <dl className="ag-trade-times">
      <div><dt>进场时间</dt><dd>{trade.entry_time}</dd></div>
      <div><dt>{trade.reason === 'OPEN' ? '估值时间' : '出场时间'}</dt><dd>{trade.exit_time?.replace(' (持仓中)', '') || '—'}</dd></div>
      <div><dt>{trade.reason === 'OPEN' ? '估值价格' : '出场价'}</dt><dd>{formatValue(trade.exit_price)}</dd></div>
    </dl>
    <dl className="ag-trade-levels">
      {details.map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}
    </dl>
    {trade.add && <p>加仓 {trade.add.lots} 手 · {trade.add.time} · 成交 {formatValue(trade.add.price)} · 新止损 {formatValue(trade.add.stop)}</p>}
    {trade.fills?.some(fill => fill.reason === 'PARTIAL') && trade.fills.filter(fill => fill.reason === 'PARTIAL').map(fill =>
      <p key={fill.time}>减仓 {fill.lots} 手 · {fill.time} · 成交 {formatValue(fill.price)}</p>)}
    <details className="ag-trade-checks">
      <summary>六项评分 <span>{trade.score}/6 <DownOutlined /></span></summary>
      <ul>{['c1', 'c2', 'c3', 'c4', 'c5', 'c6'].map(key => (
        <li key={key}>
          {trade.checks?.[key] ? <CheckCircleFilled className="ag-check-pass" /> : <CloseCircleFilled className="ag-check-fail" />}
          <span>{checks[key] || key.toUpperCase()}</span>
          <small>{trade.checks?.[key] ? '通过' : '未达标'}</small>
        </li>
      ))}</ul>
    </details>
    <RedLines decision={trade.audit} labels={redLineLabels}/>
    <ScenarioPaths decision={trade.audit}/>
  </aside>;
}
