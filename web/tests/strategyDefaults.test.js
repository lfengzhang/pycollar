import assert from 'node:assert/strict';
import test from 'node:test';
import { strategyNameMap } from '../src/constants/index.js';
import { buildStrategyParameters, defaultStrategyParameters } from '../src/utils/backtestStrategies.js';
import { COMMON_DEFAULTS, STRATEGY_DEFAULT_PARAMS, strategyDefaultParams } from '../src/utils/strategyManifest.js';

const registered = Object.keys(strategyNameMap);

test('every registered strategy has explicit defaults', () => {
    assert.deepEqual(registered.filter(name => !STRATEGY_DEFAULT_PARAMS[name]), []);
    assert.deepEqual(Object.keys(STRATEGY_DEFAULT_PARAMS).filter(name => !registered.includes(name)), []);
});

test('form defaults carry the shared baseline and per-strategy overrides', () => {
    for (const name of registered) {
        const defaults = defaultStrategyParameters(name);
        for (const [key, value] of Object.entries(COMMON_DEFAULTS)) {
            if (!(key in STRATEGY_DEFAULT_PARAMS[name])) assert.equal(defaults[key], value, `${name}.${key}`);
        }
        assert.deepEqual(defaults, strategyDefaultParams(name));
    }
});

test('task builder fallbacks agree with form defaults and never emit NaN', () => {
    for (const name of registered) {
        const form = defaultStrategyParameters(name);
        const built = buildStrategyParameters(name, {});
        for (const [key, value] of Object.entries(built)) {
            assert.equal(Number.isNaN(value), false, `${name}.${key} is NaN`);
            if (key in form) assert.equal(value, form[key], `${name}.${key}`);
        }
    }
});

test('explicit values still override the defaults', () => {
    const params = buildStrategyParameters('TrendFollowingStrategy', { fast_period: 8, slow_period: 21, atr_multiplier: 1.5 });
    assert.equal(params.fast_period, 8);
    assert.equal(params.slow_period, 21);
    assert.equal(params.atr_multiplier, 1.5);

    const partial = buildStrategyParameters('MA20MA55PartialTakeProfitStrategy', { take_profit_points: 80 });
    assert.equal(partial.take_profit_points, 80);
    const partialDefault = buildStrategyParameters('MA20MA55PartialTakeProfitStrategy', {});
    assert.equal(partialDefault.take_profit_points, 50);
});
