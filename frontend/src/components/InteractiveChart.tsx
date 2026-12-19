import React from 'react';
import { getStateFullName, formatCategoryName, formatPaymentType } from '../utils/entityFormatter';

interface CategoryBarItem {
  category: string;
  orders: number;
  revenue: number;
}

interface StateDistItem {
  state: string;
  count: number;
}

interface PaymentDistItem {
  type: string;
  count: number;
}

const EXECUTIVE_PALETTE = [
  '#2563EB',
  '#3B82F6',
  '#0D9488',
  '#4F46E5',
  '#0284C7',
  '#6366F1',
  '#0EA5E9',
  '#64748B',
];

export const CategoryRevenueChart: React.FC<{ items: CategoryBarItem[] }> = ({ items }) => {
  if (!items || items.length === 0) {
    return <div style={{ color: '#64748B' }}>No category data available.</div>;
  }

  const maxRevenue = Math.max(...items.map((i) => i.revenue), 1);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
      {items.map((item, idx) => {
        const percent = Math.round((item.revenue / maxRevenue) * 100);
        return (
          <div key={idx} style={{ display: 'flex', flexDirection: 'column', gap: '5px' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.84rem' }}>
              <span style={{ fontWeight: 600, color: '#0F172A' }}>
                {formatCategoryName(item.category)}
              </span>
              <span style={{ color: '#2563EB', fontWeight: 600, fontVariantNumeric: 'tabular-nums' }}>
                R$ {item.revenue.toLocaleString()}
                <span style={{ color: '#64748B', marginLeft: 8, fontSize: '0.78rem', fontWeight: 400 }}>
                  ({item.orders.toLocaleString()} orders)
                </span>
              </span>
            </div>
            <div
              style={{
                width: '100%',
                height: '8px',
                background: '#F1F5F9',
                border: '1px solid #E2E8F0',
                borderRadius: '999px',
                overflow: 'hidden',
              }}
            >
              <div
                style={{
                  width: `${percent}%`,
                  height: '100%',
                  background: 'linear-gradient(90deg, #2563EB 0%, #3B82F6 100%)',
                  borderRadius: '999px',
                  transition: 'width 0.8s cubic-bezier(0.16, 1, 0.3, 1)',
                }}
              />
            </div>
          </div>
        );
      })}
    </div>
  );
};

export const StateDistributionChart: React.FC<{ items: StateDistItem[] }> = ({ items }) => {
  if (!items || items.length === 0) {
    return <div style={{ color: '#64748B' }}>No state data available.</div>;
  }

  const maxCount = Math.max(...items.map((i) => i.count), 1);

  return (
    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(130px, 1fr))', gap: '12px' }}>
      {items.map((item, idx) => {
        const heightPercent = Math.max(20, Math.round((item.count / maxCount) * 100));
        return (
          <div
            key={idx}
            style={{
              background: '#FFFFFF',
              border: '1px solid #E2E8F0',
              borderRadius: '8px',
              padding: '14px 10px',
              display: 'flex',
              flexDirection: 'column',
              alignItems: 'center',
              justifyContent: 'space-between',
              height: '130px',
              boxShadow: '0 1px 2px rgba(15, 23, 42, 0.04)',
              transition: 'all 0.15s ease',
            }}
          >
            <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '3px', textAlign: 'center' }}>
              <span
                style={{
                  backgroundColor: '#EFF6FF',
                  color: '#2563EB',
                  padding: '2px 8px',
                  borderRadius: '4px',
                  fontSize: '0.78rem',
                  fontWeight: 700,
                  letterSpacing: '0.04em',
                }}
              >
                {item.state}
              </span>
              <span style={{ fontSize: '0.84rem', fontWeight: 600, color: '#0F172A', lineHeight: 1.2 }}>
                {getStateFullName(item.state)}
              </span>
            </div>
            <div
              style={{
                width: '20px',
                height: `${heightPercent * 0.45}px`,
                background: 'linear-gradient(180deg, #3B82F6 0%, #2563EB 100%)',
                borderRadius: '4px',
              }}
            />
            <div style={{ fontSize: '0.8rem', color: '#475569', fontWeight: 500, fontVariantNumeric: 'tabular-nums' }}>
              {item.count.toLocaleString()} orders
            </div>
          </div>
        );
      })}
    </div>
  );
};

export const PaymentDistributionChart: React.FC<{ items: PaymentDistItem[] }> = ({ items }) => {
  if (!items || items.length === 0) {
    return <div style={{ color: '#64748B' }}>No payment data available.</div>;
  }

  const total = items.reduce((acc, curr) => acc + curr.count, 0) || 1;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
      {/* Visual Stacked Bar */}
      <div
        style={{
          display: 'flex',
          height: '14px',
          borderRadius: '999px',
          overflow: 'hidden',
          width: '100%',
          background: '#F1F5F9',
          border: '1px solid #E2E8F0',
        }}
      >
        {items.map((p, idx) => {
          const widthPct = (p.count / total) * 100;
          return (
            <div
              key={idx}
              style={{
                width: `${widthPct}%`,
                background: EXECUTIVE_PALETTE[idx % EXECUTIVE_PALETTE.length],
                height: '100%',
              }}
              title={`${p.type}: ${p.count} (${widthPct.toFixed(1)}%)`}
            />
          );
        })}
      </div>

      {/* Legend */}
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: '14px', marginTop: 4 }}>
        {items.map((p, idx) => {
          const widthPct = ((p.count / total) * 100).toFixed(1);
          return (
            <div key={idx} style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '0.82rem' }}>
              <span
                style={{
                  width: '10px',
                  height: '10px',
                  borderRadius: '50%',
                  background: EXECUTIVE_PALETTE[idx % EXECUTIVE_PALETTE.length],
                  display: 'inline-block',
                }}
              />
              <span style={{ color: '#475569' }}>
                {formatPaymentType(p.type)}:
              </span>
              <span style={{ fontWeight: 600, color: '#0F172A', fontVariantNumeric: 'tabular-nums' }}>
                {widthPct}%
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
};
