// Single place that classifies strategies for the backtest form and task
// builder. Adding a strategy should only require updating its label/defaults
// and, if it has new sizing behaviour, one entry here.
import { ma144ExitStrategyOptions } from './ma144ExitStrategies.js';

const MA144_CROSS_EXIT = ma144ExitStrategyOptions.map(option => option.value);

export const FUSION_STRATEGIES = new Set([
    'FusionS1BEStrategy',
    'FusionS1Strategy',
    'FusionS1WinStrategy',
    'FusionS2Strategy',
]);

export const OPTIMIZABLE_STRATEGIES = new Set([
    'TrendFollowingStrategy', 'MA55BreakoutStrategy', 'DKXStrategy',
    'DKXPartialTakeProfitStrategy', 'DKXFixedTPSLStrategy',
]);

export const DKX_STRATEGIES = new Set([
    'DKXStrategy',
    'DKXPartialTakeProfitStrategy',
    'DKXFixedTPSLStrategy',
]);

export const DUAL_MA_STRATEGIES = new Set([
    ...FUSION_STRATEGIES,
    'TrendFollowingStrategy',
    'MA20MA55CrossoverStrategy',
    'MA20MA55PartialTakeProfitStrategy',
    'StockMA20MA55LongOnlyStrategy',
    'DualMAFixedTPSLStrategy',
    'MA20MA55RiskRewardStrategy',
    'MA20MA55RR3Strategy',
    'MA20MA55PointExitStrategy',
    'MA20MA55LongOnlyStrategy',
    'MA20MA55ShortOnlyStrategy',
    'MA55MA144CrossoverStrategy',
    'MA55MA144LongOnlyStrategy',
    'MA55MA144ShortOnlyStrategy',
    'MA5MA20CrossoverStrategy',
    'MA5MA55CrossoverStrategy',
    'MA20MA60CrossoverStrategy',
]);

export const FLEXIBLE_SIZE_STRATEGIES = new Set([
    'MA55BreakoutStrategy',
    'MA55TouchExitStrategy',
    'MA20MA55CrossoverStrategy',
    'MA20MA55PartialTakeProfitStrategy',
    'DKXStrategy',
    'DKXPartialTakeProfitStrategy',
    'DKXFixedTPSLStrategy',
    'StockMA20MA55LongOnlyStrategy',
    'DualMAFixedTPSLStrategy',
    'MA20MA55RiskRewardStrategy',
    'MA5MA20CrossoverStrategy',
    'MA5MA55CrossoverStrategy',
    'MA20MA60CrossoverStrategy',
]);

export const MA144_SIGNAL_STRATEGIES = new Set([
    ...MA144_CROSS_EXIT,
    'MA20MA144LongOnlyStrategy',
    'MA20MA144ShortOnlyStrategy',
    'MA20MA144LongShortStrategy',
]);

export const MA55_144_STRATEGIES = new Set([
    'MA55MA144CrossoverStrategy',
    'MA55MA144LongOnlyStrategy',
    'MA55MA144ShortOnlyStrategy',
]);

export const DIRECTIONAL_MA55_STRATEGIES = new Set([
    'MA20MA55LongOnlyStrategy',
    'MA20MA55ShortOnlyStrategy',
    'MA55MA144LongOnlyStrategy',
    'MA55MA144ShortOnlyStrategy',
]);

// Strategies that only expose the shared ATR-risk input (no size_mode radio).
export const ATR_RISK_STRATEGIES = new Set(['TrendFollowingStrategy']);

// Fixed lots only: no size_mode/ATR sizing controls are shown.
export const FIXED_SIZE_ONLY_STRATEGIES = new Set([
    ...FUSION_STRATEGIES,
    ...MA144_SIGNAL_STRATEGIES,
    ...MA55_144_STRATEGIES,
    ...DIRECTIONAL_MA55_STRATEGIES,
    'MA20MA55RR3Strategy',
    'MA20MA55PointExitStrategy',
    'MA20MA60DailyMACDStrategy',
]);

// Per-strategy defaults shared by the form initial values and the task
// builder. Keep only the values that differ from COMMON_DEFAULTS.
export const COMMON_DEFAULTS = Object.freeze({
    atr_period: 14, atr_multiplier: 3, risk_per_trade: 0.02, equity_percent: 0.1, size_mode: 'fixed',
});

export const STRATEGY_DEFAULT_PARAMS = Object.freeze({
    MA20MA144CrossExitLongShortStrategy: { fast_period: 20, slow_period: 144, exit_period: 144 },
    MA20MA144CrossExitLongOnlyStrategy: { fast_period: 20, slow_period: 144, exit_period: 144 },
    MA20MA144CrossExitShortOnlyStrategy: { fast_period: 20, slow_period: 144, exit_period: 144 },
    FusionS1BEStrategy: { fast_period: 20, slow_period: 55, macd_fast: 12, macd_slow: 26, macd_signal: 9,
        sl_mult: 1.25, be_r: 1, max_reentries: 1, fixed_size: 2 },
    FusionS1Strategy: { fast_period: 20, slow_period: 55, macd_fast: 12, macd_slow: 26, macd_signal: 9,
        sl_mult: 1.25, be_r: 1, max_reentries: 1, fixed_size: 2 },
    FusionS1WinStrategy: { fast_period: 20, slow_period: 55, macd_fast: 12, macd_slow: 26, macd_signal: 9,
        sl_mult: 1.25, be_r: 1, max_reentries: 1, fixed_size: 2 },
    FusionS2Strategy: { fast_period: 20, slow_period: 55, macd_fast: 12, macd_slow: 26, macd_signal: 9,
        sl_mult: 1.25, be_r: 1, max_reentries: 1, fixed_size: 2 },
    MA55BreakoutStrategy: { ma_period: 55 },
    MA55TouchExitStrategy: { ma_period: 55 },
    MA20MA55CrossoverStrategy: { fast_period: 20, slow_period: 55 },
    MA55MA144CrossoverStrategy: { fast_period: 55, slow_period: 144 },
    MA55MA144LongOnlyStrategy: { fast_period: 55, slow_period: 144 },
    MA55MA144ShortOnlyStrategy: { fast_period: 55, slow_period: 144 },
    MA20MA55PointExitStrategy: { fast_period: 20, slow_period: 55, take_profit_points: 100, stop_loss_points: 50 },
    MA20MA60CrossoverStrategy: { fast_period: 20, slow_period: 60 },
    MA20MA60DailyMACDStrategy: { fast_period: 20, slow_period: 60 },
    MA5MA20CrossoverStrategy: { fast_period: 5, slow_period: 20 },
    MA5MA55CrossoverStrategy: { fast_period: 5, slow_period: 55, allow_reverse: true },
    DualMAFixedTPSLStrategy: { fast_period: 20, slow_period: 55, ma_type: 'SMA', sl_mode: 'points',
        sl_value: 50, tp_mode: 'points', tp_value: 100 },
    MA20MA55RiskRewardStrategy: { atr_multiplier: 2, fast_period: 20, slow_period: 55, risk_reward_ratio: 2 },
    MA20MA55RR3Strategy: { atr_multiplier: 2, fast_period: 20, slow_period: 55, risk_reward_ratio: 3,
        exit_on_opposite_cross: false },
    MA20MA55LongOnlyStrategy: { fast_period: 20, slow_period: 55 },
    MA20MA55ShortOnlyStrategy: { fast_period: 20, slow_period: 55 },
    MA20MA144LongOnlyStrategy: { fast_period: 20, slow_period: 144, exit_period: 55 },
    MA20MA144ShortOnlyStrategy: { fast_period: 20, slow_period: 144, exit_period: 55 },
    MA20MA144LongShortStrategy: { fast_period: 20, slow_period: 144, exit_period: 55 },
    StockMA20MA55LongOnlyStrategy: { fast_period: 20, slow_period: 55 },
    MA20MA55PartialTakeProfitStrategy: { fast_period: 20, slow_period: 55, take_profit_points: 50 },
    DKXStrategy: { dkx_period: 20, dkx_ma_period: 10 },
    DKXPartialTakeProfitStrategy: { dkx_period: 20, dkx_ma_period: 10, take_profit_points: 50 },
    DKXFixedTPSLStrategy: { dkx_period: 20, dkx_ma_period: 10, take_profit_points: 100, stop_loss_points: 50 },
    TrendFollowingStrategy: { fast_period: 10, slow_period: 30, atr_multiplier: 2, use_expma: false },
});

export function strategyDefaultParams(name) {
    return { ...COMMON_DEFAULTS, ...(STRATEGY_DEFAULT_PARAMS[name] || {}) };
}

export const isFusionStrategy = name => FUSION_STRATEGIES.has(name);
export const requiresEvenLots = name => isFusionStrategy(name) && name !== 'FusionS2Strategy';
export const isDualMAStrategy = name => DUAL_MA_STRATEGIES.has(name);
export const isDKXStrategy = name => DKX_STRATEGIES.has(name);
export const usesFlexibleSize = name => FLEXIBLE_SIZE_STRATEGIES.has(name);
export const isFixedSizeOnlyStrategy = name => FIXED_SIZE_ONLY_STRATEGIES.has(name);
export const usesAtrRisk = name => ATR_RISK_STRATEGIES.has(name);
export const isMA144SignalStrategy = name => MA144_SIGNAL_STRATEGIES.has(name);
export const isMA55144Strategy = name => MA55_144_STRATEGIES.has(name);
export const isDirectionalMA55Strategy = name => DIRECTIONAL_MA55_STRATEGIES.has(name);
export const isMA144ShortStrategy = name => [
    'MA20MA144ShortOnlyStrategy', 'MA20MA144CrossExitShortOnlyStrategy',
].includes(name);
export const isMA144LongShortStrategy = name => [
    'MA20MA144LongShortStrategy', 'MA20MA144CrossExitLongShortStrategy',
].includes(name);
export const isDirectionalLongStrategy = name => [
    'MA20MA55LongOnlyStrategy', 'MA55MA144LongOnlyStrategy',
].includes(name);
