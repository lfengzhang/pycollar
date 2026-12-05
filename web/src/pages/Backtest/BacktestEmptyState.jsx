import React from 'react';
import { DashboardOutlined, LineChartOutlined, SafetyCertificateOutlined } from '@ant-design/icons';

const BacktestEmptyState = () => (
  <div style={{
    height: '100%',
    display: 'flex',
    justifyContent: 'center',
    alignItems: 'center',
    padding: 24,
  }}>
    <div style={{
      maxWidth: 520,
      width: '100%',
      background: 'var(--bg-hero)',
      border: '1px solid var(--border-subtle)',
      borderRadius: 18,
      padding: '36px 32px',
      textAlign: 'center',
      boxShadow: 'var(--shadow-card)',
    }}>
      <div style={{ width: 58, height: 58, margin: '0 auto 16px', borderRadius: 16, background: 'var(--brand-soft)', border: '1px solid var(--brand-border)', display: 'grid', placeItems: 'center', fontSize: 26, color: 'var(--brand)' }}>
        <LineChartOutlined />
      </div>
      <div style={{ fontSize: 18, fontWeight: 700, color: 'var(--text-primary)', marginBottom: 8 }}>策略回测可视化工作台</div>
      <div style={{ fontSize: 13, color: 'var(--text-secondary)', lineHeight: 1.7, marginBottom: 20 }}>
        支持多品种 × 多策略组合回测、具体合约日期设置、水下回撤分析及 K 线信号标注。请在左侧完成配置后点击「开始回测」。
      </div>
      <div style={{ display: 'flex', justifyContent: 'center', gap: 16, fontSize: 12, color: 'var(--text-muted)', flexWrap: 'wrap' }}>
        <span><DashboardOutlined style={{ marginRight: 4, color: 'var(--brand)' }} />多维绩效</span>
        <span><LineChartOutlined style={{ marginRight: 4, color: 'var(--brand)' }} />权益与回撤联动</span>
        <span><SafetyCertificateOutlined style={{ marginRight: 4, color: 'var(--brand)' }} />保证金口径</span>
      </div>
    </div>
  </div>
);

export default BacktestEmptyState;
