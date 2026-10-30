import React, { useEffect, useState } from 'react';
import { FileSpreadsheet } from 'lucide-react';
import { DatasetTable } from '../components/DatasetTable';
import { apiService } from '../services/api';
import type { DatasetSummaryResponse } from '../types';

interface DatasetExplorerProps {
  summary: DatasetSummaryResponse | null;
}

export const DatasetExplorer: React.FC<DatasetExplorerProps> = ({ summary }) => {
  const [orders, setOrders] = useState<Record<string, any>[]>([]);
  const [totalOrders, setTotalOrders] = useState(0);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    async function fetchOrders() {
      setLoading(true);
      try {
        const res = await apiService.getOrders('sample_orders.csv', 100, 0);
        setOrders(res.records);
        setTotalOrders(res.total);
      } catch (e) {
        console.error('Failed to fetch orders:', e);
      } finally {
        setLoading(false);
      }
    }
    fetchOrders();
  }, []);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '28px' }}>
      {/* Overview Card */}
      <div className="glass-card">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '16px' }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '6px' }}>
              <FileSpreadsheet size={20} color="var(--aurora-cyan)" />
              <h2 style={{ fontSize: '1.35rem' }}>Olist Brazilian E-Commerce Dataset</h2>
            </div>
            <p style={{ color: 'var(--text-secondary)', fontSize: '0.88rem' }}>
              Ingested from <code>backend/data/olist/sample_orders.csv</code>.
              Complete multi-channel marketplace telemetry with real delivery logs, payments, customer locations, and review ratings.
            </p>
          </div>

          <div style={{ display: 'flex', gap: '20px' }}>
            <div style={{ textAlign: 'right' }}>
              <div style={{ fontSize: '1.4rem', fontWeight: 700, color: 'var(--aurora-cyan)' }}>
                {summary?.total_rows || totalOrders}
              </div>
              <div style={{ fontSize: '0.76rem', color: 'var(--text-muted)', textTransform: 'uppercase' }}>
                Indexed Orders
              </div>
            </div>
            <div style={{ textAlign: 'right' }}>
              <div style={{ fontSize: '1.4rem', fontWeight: 700, color: 'var(--aurora-blue)' }}>
                {summary?.total_columns || 12}
              </div>
              <div style={{ fontSize: '0.76rem', color: 'var(--text-muted)', textTransform: 'uppercase' }}>
                Schema Attributes
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Schema Attributes Dictionary */}
      <div className="glass-card">
        <h3 style={{ fontSize: '1.1rem', marginBottom: '14px' }}>Schema Architecture & Data Types</h3>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: '12px' }}>
          {summary?.columns.map((col) => (
            <div
              key={col.name}
              style={{
                background: 'rgba(255, 255, 255, 0.02)',
                border: '1px solid var(--border-subtle)',
                borderRadius: 'var(--radius-sm)',
                padding: '12px 14px',
              }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 4 }}>
                <span style={{ fontWeight: 600, fontSize: '0.86rem', color: 'var(--text-primary)' }}>
                  {col.name}
                </span>
                <span
                  style={{
                    fontSize: '0.72rem',
                    fontFamily: 'var(--font-mono)',
                    padding: '2px 6px',
                    borderRadius: '4px',
                    background: 'rgba(79, 172, 254, 0.1)',
                    color: 'var(--aurora-blue)',
                  }}
                >
                  {col.dtype}
                </span>
              </div>
              <div style={{ fontSize: '0.76rem', color: 'var(--text-muted)' }}>
                {col.unique_count} distinct values • {col.non_null_count} non-null
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Tabular Dataset Explorer */}
      <div className="glass-card">
        <div style={{ marginBottom: '16px' }}>
          <h3 style={{ fontSize: '1.1rem' }}>Interactive Records Browser</h3>
          <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
            Search, inspect, and evaluate raw order records loaded in memory
          </span>
        </div>

        {loading ? (
          <div style={{ color: 'var(--text-muted)', padding: '20px 0' }}>Streaming records from SQLite/Pandas...</div>
        ) : (
          <DatasetTable records={orders} totalCount={totalOrders} />
        )}
      </div>
    </div>
  );
};
