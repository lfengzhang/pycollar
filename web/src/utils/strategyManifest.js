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
