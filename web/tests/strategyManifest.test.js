import assert from 'node:assert/strict';
import test from 'node:test';
import { strategyNameMap } from '../src/constants/index.js';
import {
    ATR_RISK_STRATEGIES, DUAL_MA_STRATEGIES, DKX_STRATEGIES, FIXED_SIZE_ONLY_STRATEGIES,
    FLEXIBLE_SIZE_STRATEGIES, FUSION_STRATEGIES, MA144_SIGNAL_STRATEGIES, OPTIMIZABLE_STRATEGIES,
    isDirectionalLongStrategy, isDirectionalMA55Strategy, isDKXStrategy, isDualMAStrategy,
    isFixedSizeOnlyStrategy, isFusionStrategy, isMA144LongShortStrategy, isMA144ShortStrategy,
    isMA144SignalStrategy, isMA55144Strategy, requiresEvenLots, usesAtrRisk, usesFlexibleSize,
} from '../src/utils/strategyManifest.js';

const registered = new Set(Object.keys(strategyNameMap));
const BREAKOUT = new Set(['MA55BreakoutStrategy', 'MA55TouchExitStrategy', 'MA20MA60DailyMACDStrategy']);
const FORM_FAMILIES = [DUAL_MA_STRATEGIES, DKX_STRATEGIES, MA144_SIGNAL_STRATEGIES, BREAKOUT];

test('every registered strategy belongs to exactly one form family', () => {
    const classified = new Set(FORM_FAMILIES.flatMap(group => [...group]));
    assert.deepEqual([...registered].filter(name => !classified.has(name)), []);
    assert.deepEqual([...classified].filter(name => !registered.has(name)), []);
    for (let left = 0; left < FORM_FAMILIES.length; left += 1) {
        for (let right = left + 1; right < FORM_FAMILIES.length; right += 1) {
            const overlap = [...FORM_FAMILIES[left]].filter(name => FORM_FAMILIES[right].has(name));
            assert.deepEqual(overlap, [], `${left}/${right} overlap`);
        }
    }
});

test('sizing controls cover every strategy exactly once', () => {
    const sizing = [FIXED_SIZE_ONLY_STRATEGIES, FLEXIBLE_SIZE_STRATEGIES, ATR_RISK_STRATEGIES];
    const covered = new Set(sizing.flatMap(group => [...group]));
    assert.deepEqual([...registered].filter(name => !covered.has(name)), []);
    assert.deepEqual([...covered].filter(name => !registered.has(name)), []);
    for (let left = 0; left < sizing.length; left += 1) {
        for (let right = left + 1; right < sizing.length; right += 1) {
            assert.deepEqual([...sizing[left]].filter(name => sizing[right].has(name)), []);
        }
    }
});

test('capability helpers agree with their sets', () => {
    for (const name of registered) {
        assert.equal(isDualMAStrategy(name), DUAL_MA_STRATEGIES.has(name));
        assert.equal(isDKXStrategy(name), DKX_STRATEGIES.has(name));
        assert.equal(isMA144SignalStrategy(name), MA144_SIGNAL_STRATEGIES.has(name));
        assert.equal(isFixedSizeOnlyStrategy(name), FIXED_SIZE_ONLY_STRATEGIES.has(name));
        assert.equal(usesFlexibleSize(name), FLEXIBLE_SIZE_STRATEGIES.has(name));
        assert.equal(usesAtrRisk(name), ATR_RISK_STRATEGIES.has(name));
        assert.equal(isFusionStrategy(name), FUSION_STRATEGIES.has(name));
    }
});

test('fusion half-position strategies keep the even-lot rule', () => {
    for (const name of FUSION_STRATEGIES) {
        assert.equal(requiresEvenLots(name), name !== 'FusionS2Strategy', name);
    }
});

test('all capability sets stay inside the registered strategy names', () => {
    for (const group of [DUAL_MA_STRATEGIES, DKX_STRATEGIES, MA144_SIGNAL_STRATEGIES,
        FIXED_SIZE_ONLY_STRATEGIES, FLEXIBLE_SIZE_STRATEGIES, ATR_RISK_STRATEGIES,
        FUSION_STRATEGIES, OPTIMIZABLE_STRATEGIES]) {
        assert.deepEqual([...group].filter(name => !registered.has(name)), []);
    }
});

test('direction and MA144 exit helpers match their strategy names', () => {
    assert.equal(isMA144ShortStrategy('MA20MA144CrossExitShortOnlyStrategy'), true);
    assert.equal(isMA144ShortStrategy('MA20MA144LongOnlyStrategy'), false);
    assert.equal(isMA144LongShortStrategy('MA20MA144CrossExitLongShortStrategy'), true);
    assert.equal(isDirectionalMA55Strategy('MA55MA144ShortOnlyStrategy'), true);
    assert.equal(isDirectionalLongStrategy('MA20MA55LongOnlyStrategy'), true);
    assert.equal(isDirectionalLongStrategy('MA20MA55ShortOnlyStrategy'), false);
    assert.equal(isMA55144Strategy('MA55MA144CrossoverStrategy'), true);
    assert.equal(isMA55144Strategy('MA20MA55CrossoverStrategy'), false);
});
