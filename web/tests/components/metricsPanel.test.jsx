import React from 'react';
import { describe, expect, it } from 'vitest';
import { render, waitFor } from '@testing-library/react';
import MetricsPanel from '../../src/components/MetricsPanel.jsx';

const metrics = {
  calculation_version: 4,
  initial_cash: 10000,
  final_value: 11234,
  net_profit: 1234,
  return_rate: 12.34,
  sharpe_ratio: 1.2,
  max_drawdown: 8.5,
  total_trades: 10,
  won_trades: 5,
  lost_trades: 5,
  flat_trades: 0,
  win_rate: 50,
  one_hand_net_profit: 123.4,
  one_hand_profit_pct: 10,
  one_hand_return_basis: 'entry_margin',
  max_capital_usage: 22.5,
  total_commission: 12,
  max_profit_points: 300,
  max_loss_points: 100,
  used_size: 2,
};

describe('MetricsPanel', () => {
  it('renders the account metrics from the backend payload', async () => {
    render(<MetricsPanel metrics={metrics} />);
    await waitFor(() => expect(document.body.textContent).toContain('账户收益率'));
    expect(document.body.textContent).toContain('12.34');
    expect(document.body.textContent).toContain('50.00');
    expect(document.body.textContent).toContain('8.50');
  });

  it('renders nothing without metrics', () => {
    const { container } = render(<MetricsPanel />);
    expect(container.textContent).toBe('');
  });
});
