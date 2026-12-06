import React from 'react';
import { describe, expect, it, vi, beforeEach } from 'vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';

const { get } = vi.hoisted(() => ({ get: vi.fn() }));
vi.mock('../../src/utils/api.js', () => ({ default: { get, isCancel: () => false } }));

import MarketQuoteBar from '../../src/pages/RecentNews/MarketQuoteBar.jsx';

function payload(close) {
  return {
    quotes: ['UKOIL', 'USOIL', 'XAGUSD'].map((code, index) => ({
      code, name: code, status: 'success', close: close + index, precision: 2,
      unit: '美元/桶', time: '2026-12-06T03:00:00Z', fetched_at: '2026-12-06T03:00:05Z',
      delayed: false, cached: false,
    })),
  };
}

describe('MarketQuoteBar', () => {
  beforeEach(() => get.mockReset());

  it('keeps the previous quotes visible while a manual refresh is pending', async () => {
    get.mockResolvedValueOnce({ data: payload(100) });
    render(<MarketQuoteBar />);

    await waitFor(() => expect(document.body.textContent).toContain('100.00'));
    expect(screen.getAllByText('已更新')).toHaveLength(3);

    let resolveRefresh;
    get.mockReturnValueOnce(new Promise(resolve => { resolveRefresh = resolve; }));
    fireEvent.click(screen.getByRole('button', { name: /刷新行情/ }));

    await waitFor(() => expect(screen.getAllByText('更新中')).toHaveLength(3));
    expect(document.body.textContent).toContain('100.00');
    expect(screen.getAllByText('上次获取的价格')).toHaveLength(3);

    resolveRefresh({ data: payload(200) });
    await waitFor(() => expect(document.body.textContent).toContain('200.00'));
    expect(screen.getAllByText('已更新')).toHaveLength(3);
  });

  it('marks the retained snapshot when a refresh fails', async () => {
    get.mockResolvedValueOnce({ data: payload(100) });
    render(<MarketQuoteBar />);
    await waitFor(() => expect(document.body.textContent).toContain('100.00'));

    get.mockRejectedValueOnce(new Error('offline'));
    fireEvent.click(screen.getByRole('button', { name: /刷新行情/ }));

    await waitFor(() => expect(screen.getAllByText('刷新失败')).toHaveLength(3));
    expect(document.body.textContent).toContain('100.00');
    expect(screen.getAllByText('上次获取的价格')).toHaveLength(3);
    expect(screen.getByText('行情暂时获取失败，请稍后刷新。')).toBeTruthy();
  });
});
