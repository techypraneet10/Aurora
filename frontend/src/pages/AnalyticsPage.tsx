import React, { useEffect, useState } from 'react';
import { Network, Layers } from 'lucide-react';
import { apiService } from '../services/api';
import type { ClusteringResponse, DatasetSummaryResponse } from '../types';

interface AnalyticsPageProps {
  summary: DatasetSummaryResponse | null;
}

export const AnalyticsPage: React.FC<AnalyticsPageProps> = ({ summary }) => {
  const [clustering, setClustering] = useState<ClusteringResponse | null>(null);
  const [clusterCount, setClusterCount] = useState<number>(3);
  const [loadingClusters, setLoadingClusters] = useState(false);

  useEffect(() => {
    async function loadClustering() {
      setLoadingClusters(true);
      try {
        const data = await apiService.getClustering('sample_orders.csv', clusterCount);
        setClustering(data);
      } catch (e) {
        console.error('Failed to load clustering:', e);
      } finally {
        setLoadingClusters(false);
      }
    }
    loadClustering();
  }, [clusterCount]);

  const correlations = summary?.correlations || {};
  const corrKeys = Object.keys(correlations);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '28px' }}>
      {/* Header Info */}
      <div className="glass-card">
        <h2 style={{ fontSize: '1.4rem', marginBottom: '8px' }}>Statistical Modeling & Exploratory Analytics</h2>
        <p style={{ color: 'var(--text-secondary)', fontSize: '0.9rem' }}>
          Real mathematical analysis driven by Pandas and Scikit-Learn on the Olist e-commerce dataset.
          Evaluating correlation structures and unsupervised customer behavioral clusters.
        </p>
      </div>

      {/* Scikit-Learn KMeans Clustering */}
      <div className="glass-card">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '20px' }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <Layers size={18} color="var(--aurora-cyan)" />
              <h3 style={{ fontSize: '1.15rem' }}>Scikit-Learn KMeans Unsupervised Segmentation</h3>
            </div>
            <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
              Clusters derived from StandardScaler normalized features (Payment Value & Delivery Transit Days)
            </span>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
            <label style={{ fontSize: '0.82rem', color: 'var(--text-secondary)' }}>K-Clusters:</label>
            <select
              value={clusterCount}
              onChange={(e) => setClusterCount(Number(e.target.value))}
              style={{
                background: '#FFFFFF',
                color: '#0F172A',
                border: '1px solid #CBD5E1',
                borderRadius: '6px',
                padding: '6px 12px',
                fontSize: '0.85rem',
                outline: 'none',
              }}
            >
              <option value={2}>2 Clusters</option>
              <option value={3}>3 Clusters</option>
              <option value={4}>4 Clusters</option>
              <option value={5}>5 Clusters</option>
            </select>
          </div>
        </div>

        {loadingClusters ? (
          <div style={{ color: '#64748B', padding: '20px 0' }}>Fitting KMeans model in scikit-learn...</div>
        ) : (
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '16px' }}>
            {clustering?.segments.map((seg) => (
              <div
                key={seg.cluster_id}
                style={{
                  background: '#FFFFFF',
                  border: '1px solid #E2E8F0',
                  borderRadius: '8px',
                  padding: '18px',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: '8px',
                  boxShadow: '0 1px 2px rgba(15, 23, 42, 0.04)',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <span style={{ fontWeight: 700, color: '#2563EB' }}>
                    Cluster {seg.cluster_id + 1}
                  </span>
                  <span
                    style={{
                      fontSize: '0.75rem',
                      padding: '2px 8px',
                      borderRadius: '999px',
                      background: '#EFF6FF',
                      color: '#2563EB',
                      border: '1px solid #BFDBFE',
                      fontWeight: 600,
                    }}
                  >
                    {seg.size} orders
                  </span>
                </div>
                <div style={{ fontSize: '0.84rem', color: '#475569', marginTop: 4 }}>
                  Avg Order: <strong style={{ color: '#0F172A' }}>R$ {seg.avg_payment_value.toFixed(2)}</strong>
                </div>
                <div style={{ fontSize: '0.84rem', color: '#475569' }}>
                  Avg Transit: <strong style={{ color: '#0F172A' }}>{seg.avg_delivery_days} days</strong>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Pearson Correlation Matrix */}
      <div className="glass-card">
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '18px' }}>
          <Network size={18} color="#2563EB" />
          <div>
            <h3 style={{ fontSize: '1.15rem', color: '#0F172A' }}>Empirical Correlation Matrix</h3>
            <span style={{ fontSize: '0.8rem', color: '#64748B' }}>
              Pearson correlation coefficients calculated across numeric variables
            </span>
          </div>
        </div>

        {corrKeys.length === 0 ? (
          <div style={{ color: '#64748B' }}>No correlation data calculated.</div>
        ) : (
          <div className="data-table-container">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Variable</th>
                  {corrKeys.map((k) => (
                    <th key={k}>{k.replace(/_/g, ' ')}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {corrKeys.map((rowKey) => (
                  <tr key={rowKey}>
                    <td style={{ fontWeight: 600, color: '#2563EB' }}>
                      {rowKey.replace(/_/g, ' ')}
                    </td>
                    {corrKeys.map((colKey) => {
                      const val = correlations[rowKey]?.[colKey] ?? 0;
                      const isHigh = Math.abs(val) > 0.4 && val !== 1;
                      return (
                        <td
                          key={colKey}
                          style={{
                            fontFamily: 'var(--font-mono)',
                            color:
                              val === 1
                                ? '#94A3B8'
                                : isHigh
                                ? '#2563EB'
                                : '#0F172A',
                            fontWeight: isHigh ? 700 : 400,
                          }}
                        >
                          {val.toFixed(3)}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Descriptive Statistics Table */}
      <div className="glass-card">
        <h3 style={{ fontSize: '1.15rem', marginBottom: '14px', color: '#0F172A' }}>Numeric Variable Distribution Summary</h3>
        <div className="data-table-container">
          <table className="data-table">
            <thead>
              <tr>
                <th>Feature</th>
                <th>Mean</th>
                <th>Std Dev</th>
                <th>Min</th>
                <th>25%</th>
                <th>Median (50%)</th>
                <th>75%</th>
                <th>Max</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(summary?.numeric_summaries || {}).map(([key, stat]) => (
                <tr key={key}>
                  <td style={{ fontWeight: 600, color: '#0F172A' }}>{key.replace(/_/g, ' ')}</td>
                  <td style={{ fontFamily: 'var(--font-mono)' }}>{stat.mean.toLocaleString()}</td>
                  <td style={{ fontFamily: 'var(--font-mono)' }}>{stat.std.toLocaleString()}</td>
                  <td style={{ fontFamily: 'var(--font-mono)' }}>{stat.min.toLocaleString()}</td>
                  <td style={{ fontFamily: 'var(--font-mono)' }}>{stat.q25.toLocaleString()}</td>
                  <td style={{ fontFamily: 'var(--font-mono)', color: '#2563EB', fontWeight: 700 }}>
                    {stat.median.toLocaleString()}
                  </td>
                  <td style={{ fontFamily: 'var(--font-mono)' }}>{stat.q75.toLocaleString()}</td>
                  <td style={{ fontFamily: 'var(--font-mono)' }}>{stat.max.toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
