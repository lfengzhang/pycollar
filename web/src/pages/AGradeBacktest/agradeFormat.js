export const QUICK_PRESETS = [
  { label: '焦煤', product: 'JM0' },
  { label: '纯碱', product: 'SA0' },
  { label: '玻璃', product: 'FG0' },
  { label: '燃油', product: 'FU0' },
  { label: '甲醇', product: 'MA0' },
  { label: '棕榈油', product: 'P0' },
  { label: '沪银', product: 'AG0' },
  { label: '原油', product: 'SC0' },
];
export const FINANCIAL_PRODUCTS = new Set(['IF0', 'IH0', 'IC0', 'IM0', 'T0', 'TF0', 'TS0', 'TL0']);

const REASON_META = {
  STOP: { text: '触及止损', color: 'green' },
  BE: { text: '保本出场', color: 'default' },
  'PARTIAL+BE': { text: '减半锁盈+保本', color: 'gold' },
  MA20_2_CLOSES: { text: '连续两根破 MA20', color: 'blue' },
  SESSION_EXIT: { text: '闭市风控出场', color: 'default' },
  OPEN: { text: '持仓中', color: 'processing' },
};
export const PROVIDERS = [
  { value: 'tqsdk', label: '天勤 TqSdk' },
  { value: 'tdx', label: '通达信直连' },
  { value: 'gm', label: '掘金量化' },
];

export function formatValue(value, digits = 2) {
  return Number.isFinite(value) ? value.toLocaleString('zh-CN', { maximumFractionDigits: digits }) : '—';
}

export function signedValue(value, unit, digits = 2) {
  return Number.isFinite(value) ? `${value > 0 ? '+' : ''}${formatValue(value, digits)}${unit}` : '—';
}

export function tradeDirection(direction) {
  return direction === 'LONG' ? '做多' : '做空';
}

export function tradeReason(reason) {
  if (reason?.startsWith('TP_')) return { text: `止盈 ${reason.slice(3)}`, color: 'gold' };
  return REASON_META[reason] || { text: reason || '—', color: 'default' };
}

export function returnTone(value) {
  return value > 0 ? 'ag-positive' : value < 0 ? 'ag-negative' : undefined;
}
