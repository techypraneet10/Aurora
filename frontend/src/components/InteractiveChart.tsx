import React from 'react';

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

export const CategoryRevenueChart: React.FC<{ items: CategoryBarItem[] }> = ({ items }) => {
  if (!items || items.length === 0) {
    return <div style={{ color: 'var(--text-muted)' }}>No category data available.</div>;
  }

  const maxRevenue = Math.max(...items.map((i) => i.revenue), 1);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
      {items.map((item, idx) => {
        const percent = Math.round((item.revenue / maxRevenue) * 100);
        return (
          <div key={idx} style={{ display: 'flex', flexDirection: 'column', gap: '5px' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.84rem' }}>
              <span style={{ fontWeight: 600, color: 'var(--text-primary)', textTransform: 'capitalize' }}>
                {item.category.replace(/_/g, ' ')}
              </span>
              <span style={{ color: 'var(--aurora-cyan)', fontFamily: 'var(--font-mono)' }}>
                R$ {item.revenue.toLocaleString()}
                <span style={{ color: 'var(--text-muted)', marginLeft: 8, fontSize: '0.78rem' }}>
                  ({item.orders} orders)
                </span>
              </span>
            </div>
            <div
              style={{
                width: '100%',
                height: '8px',
                background: 'rgba(255, 255, 255, 0.05)',
                borderRadius: '999px',
                overflow: 'hidden',
              }}
            >
              <div
                style={{
                  width: `${percent}%`,
                  height: '100%',
                  background: 'var(--gradient-aurora)',
                  borderRadius: '999px',
                  boxShadow: '0 0 10px rgba(0, 242, 254, 0.3)',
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
    return <div style={{ color: 'var(--text-muted)' }}>No state data available.</div>;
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
              background: 'rgba(255, 255, 255, 0.02)',
              border: '1px solid var(--border-subtle)',
              borderRadius: 'var(--radius-md)',
              padding: '14px 10px',
              display: 'flex',
              flexDirection: 'column',
              alignItems: 'center',
              justifyContent: 'space-between',
              height: '130px',
              transition: 'var(--transition-fast)',
            }}
          >
            <div style={{ fontWeight: 700, fontSize: '1.25rem', color: 'var(--aurora-blue)' }}>
              {item.state}
            </div>
            <div
              style={{
                width: '18px',
                height: `${heightPercent * 0.5}px`,
                background: 'var(--gradient-purple)',
                borderRadius: '4px',
              }}
            />
            <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
              {item.count} orders
            </div>
          </div>
        );
      })}
    </div>
  );
};

export const PaymentDistributionChart: React.FC<{ items: PaymentDistItem[] }> = ({ items }) => {
  if (!items || items.length === 0) {
    return <div style={{ color: 'var(--text-muted)' }}>No payment data available.</div>;
  }

  const total = items.reduce((acc, curr) => acc + curr.count, 0) || 1;

  const colorPalette = [
    'var(--aurora-cyan)',
    'var(--aurora-violet)',
    'var(--aurora-emerald)',
    'var(--aurora-amber)',
  ];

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
          background: 'rgba(255, 255, 255, 0.05)',
        }}
      >
        {items.map((p, idx) => {
          const widthPct = (p.count / total) * 100;
          return (
            <div
              key={idx}
              style={{
                width: `${widthPct}%`,
                background: colorPalette[idx % colorPalette.length],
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
                  background: colorPalette[idx % colorPalette.length],
                  display: 'inline-block',
                }}
              />
              <span style={{ textTransform: 'capitalize', color: 'var(--text-secondary)' }}>
                {p.type.replace(/_/g, ' ')}:
              </span>
              <span style={{ fontWeight: 600, color: 'var(--text-primary)' }}>{widthPct}%</span>
            </div>
          );
        })}
      </div>
    </div>
  );
};
