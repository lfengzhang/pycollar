import { finiteNumber } from './backtestAnalytics.js';

// Kept here for existing callers/tests; account return is defined once in
// backtestAnalytics so reports cannot drift from the history board.
export { accountReturn } from './backtestAnalytics.js';

export function contractEstimate({ price, multiplier = 1, initialCash, marginRate = 0.12, marketType = 'futures', commissionRate = 0.0001, commissionPerLot = 0 }) {
    const quote = finiteNumber(price);
    const lot = finiteNumber(multiplier);
    const cash = finiteNumber(initialCash);
    const margin = marketType === 'stock' ? 1 : finiteNumber(marginRate);
    const rate = finiteNumber(commissionRate);
    const perLot = finiteNumber(commissionPerLot);
    if (!(quote > 0 && lot > 0 && cash !== null && cash >= 0 && margin > 0 && margin <= 1)) return null;
    const notional = quote * lot;
    const collateral = notional * margin;
    if (rate === null || rate < 0 || rate > 1 || perLot === null || perLot < 0) return null;
    const openingFee = notional * rate + perLot;
    if (!Number.isFinite(openingFee) || !Number.isFinite(collateral)) return null;
    return { price: quote, multiplier: lot, marginRate: margin, notional, collateral,
        maxHands: Math.floor(cash / (collateral + openingFee)) };
}
