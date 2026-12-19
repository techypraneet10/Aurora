import React, { useEffect, useState } from 'react';
import { Activity, Award, Layers, RefreshCw } from 'lucide-react';
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { apiService } from '../services/api';

export const AIPerformancePanel: React.FC = () => {
  const [overview, setOverview] = useState<any>(null);
  const [traces, setTraces] = useState<any[]>([]);
  const [benchmarks, setBenchmarks] = useState<any[]>([]);
  const [selectedCases, setSelectedCases] = useState<any[]>([]);
  const [selectedBmId, setSelectedBmId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const loadAll = async () => {
    setLoading(true);
    try {
      const [ov, tr, bm] = await Promise.all([
        apiService.getLlmopsOverview(),
        apiService.getLlmopsTraces(20),
        apiService.getLlmopsBenchmarks(),
      ]);
      setOverview(ov);
      setTraces(tr);
      setBenchmarks(bm);
      if (bm.length > 0 && !selectedBmId) {
        setSelectedBmId(bm[0].benchmark_run_id);
        const cs = await apiService.getLlmopsBenchmarkCases(bm[0].benchmark_run_id);
        setSelectedCases(cs);
      }
    } catch {
      // Handled gracefully if user lacks permission or no data yet
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const handleSelectBenchmark = async (bmId: string) => {
    setSelectedBmId(bmId);
    try {
      const cs = await apiService.getLlmopsBenchmarkCases(bmId);
      setSelectedCases(cs);
    } catch {
      setSelectedCases([]);
    }
  };

  const activeBenchmark = benchmarks.find((b) => b.benchmark_run_id === selectedBmId) || benchmarks[0];
  const categoryData = activeBenchmark?.summary?.by_category
    ? Object.entries(activeBenchmark.summary.by_category).map(([cat, vals]: [string, any]) => ({
        category: cat,
        passed: vals.passed,
        failed: vals.failed,
      }))
    : [];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
      <div className="glass-card" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
          <Activity size={20} color="#2563EB" />
          <div>
            <h3 style={{ margin: 0, fontSize: '1.15rem' }}>AI Performance, LLMOps &amp; Benchmark Evaluation</h3>
            <p style={{ margin: 0, fontSize: '0.82rem', color: '#64748B' }}>
              Live operational telemetry (workspace-scoped) vs. frozen AURORA Olist Evaluation v1.0 benchmarks.
            </p>
          </div>
        </div>
        <button className="btn btn-secondary" onClick={loadAll} disabled={loading} style={{ fontSize: '0.8rem' }}>
          <RefreshCw size={14} />
          <span>{loading ? 'Refreshing...' : 'Refresh Telemetry'}</span>
        </button>
      </div>

      {/* Live Operational Telemetry KPIs */}
      {overview && (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(175px, 1fr))', gap: '12px' }}>
          <div className="glass-card">
            <div style={{ fontSize: '0.72rem', color: '#64748B', fontWeight: 700 }}>TELEMETRY MODE</div>
            <div style={{ fontSize: '1rem', fontWeight: 800, color: '#0F172A', marginTop: 4 }}>{overview.telemetry_mode}</div>
          </div>
          <div className="glass-card">
            <div style={{ fontSize: '0.72rem', color: '#64748B', fontWeight: 700 }}>ATTEMPTED / COMPLETED</div>
            <div style={{ fontSize: '1.15rem', fontWeight: 800, color: '#0F172A', marginTop: 4 }}>
              {overview.total_attempted} / {overview.completed}
            </div>
          </div>
          <div className="glass-card">
            <div style={{ fontSize: '0.72rem', color: '#64748B', fontWeight: 700 }}>P50 / P95 LATENCY</div>
            <div style={{ fontSize: '1.1rem', fontWeight: 800, color: '#0F172A', marginTop: 4 }}>
              {overview.p50_latency_ms}ms / {overview.p95_latency_ms}ms
            </div>
          </div>
          <div className="glass-card">
            <div style={{ fontSize: '0.72rem', color: '#64748B', fontWeight: 700 }}>MEASURED TOKENS</div>
            <div style={{ fontSize: '1.1rem', fontWeight: 800, color: '#0F172A', marginTop: 4 }}>
              {overview.total_measured_tokens !== null ? overview.total_measured_tokens.toLocaleString() : 'N/A'}
            </div>
          </div>
          <div className="glass-card">
            <div style={{ fontSize: '0.72rem', color: '#64748B', fontWeight: 700 }}>EST. API COST (USD)</div>
            <div style={{ fontSize: '1.1rem', fontWeight: 800, color: '#0F172A', marginTop: 4 }}>
              {overview.estimated_cost_usd !== null ? `$${overview.estimated_cost_usd.toFixed(6)}` : 'N/A'}
            </div>
          </div>
        </div>
      )}

      {/* Benchmark Explorer */}
      {benchmarks.length > 0 && activeBenchmark && (
        <div className="glass-card">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 14, flexWrap: 'wrap', gap: 10 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontWeight: 700 }}>
              <Award size={18} color="#2563EB" />
              <span>Benchmark Explorer — {activeBenchmark.benchmark_name}</span>
            </div>
            <select
              aria-label="Select Benchmark Run"
              value={selectedBmId || ''}
              onChange={(e) => handleSelectBenchmark(e.target.value)}
              style={{ padding: '6px 10px', borderRadius: 6, border: '1px solid #CBD5E1', fontSize: '0.8rem' }}
            >
              {benchmarks.map((b) => (
                <option key={b.benchmark_run_id} value={b.benchmark_run_id}>
                  {b.split.toUpperCase()} • {b.completed_cases}/{b.total_cases} passed • {b.model_id}
                </option>
              ))}
            </select>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(170px, 1fr))', gap: '10px', marginBottom: 16 }}>
            <div style={{ padding: 10, borderRadius: 8, backgroundColor: '#F8FAFC', border: '1px solid #E2E8F0' }}>
              <div style={{ fontSize: '0.7rem', color: '#64748B', fontWeight: 700 }}>EXECUTION ACCURACY</div>
              <div style={{ fontSize: '1.1rem', fontWeight: 800 }}>
                {activeBenchmark.summary?.execution_accuracy_fraction || 'N/A'} (
                {activeBenchmark.execution_accuracy !== null ? `${(activeBenchmark.execution_accuracy * 100).toFixed(1)}%` : 'N/A'})
              </div>
            </div>
            <div style={{ padding: 10, borderRadius: 8, backgroundColor: '#F8FAFC', border: '1px solid #E2E8F0' }}>
              <div style={{ fontSize: '0.7rem', color: '#64748B', fontWeight: 700 }}>FIRST-PASS ACCURACY</div>
              <div style={{ fontSize: '1.1rem', fontWeight: 800 }}>
                {activeBenchmark.summary?.first_pass_fraction || 'N/A'}
              </div>
            </div>
            <div style={{ padding: 10, borderRadius: 8, backgroundColor: '#F8FAFC', border: '1px solid #E2E8F0' }}>
              <div style={{ fontSize: '0.7rem', color: '#64748B', fontWeight: 700 }}>EVIDENCE CORRECTNESS</div>
              <div style={{ fontSize: '1.1rem', fontWeight: 800 }}>
                {activeBenchmark.evidence_correctness !== null ? `${(activeBenchmark.evidence_correctness * 100).toFixed(1)}%` : 'N/A'}
              </div>
            </div>
            <div style={{ padding: 10, borderRadius: 8, backgroundColor: '#F8FAFC', border: '1px solid #E2E8F0' }}>
              <div style={{ fontSize: '0.7rem', color: '#64748B', fontWeight: 700 }}>P50 / P95 LATENCY</div>
              <div style={{ fontSize: '1.05rem', fontWeight: 800 }}>
                {activeBenchmark.p50_latency_ms}ms / {activeBenchmark.p95_latency_ms}ms
              </div>
            </div>
          </div>

          {categoryData.length > 0 && (
            <div style={{ height: 220, marginBottom: 16 }}>
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={categoryData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="category" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend />
                  <Bar dataKey="passed" name="Passed" fill="#16A34A" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="failed" name="Failed" fill="#DC2626" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}

          {selectedCases.length > 0 && (
            <div style={{ maxHeight: 240, overflowY: 'auto' }}>
              <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.78rem' }}>
                <thead>
                  <tr style={{ textAlign: 'left', borderBottom: '1px solid #E2E8F0', color: '#64748B' }}>
                    <th style={{ padding: '6px 8px' }}>Case ID</th>
                    <th style={{ padding: '6px 8px' }}>Category</th>
                    <th style={{ padding: '6px 8px' }}>Result</th>
                    <th style={{ padding: '6px 8px' }}>Latency</th>
                    <th style={{ padding: '6px 8px' }}>Failure Taxonomy</th>
                  </tr>
                </thead>
                <tbody>
                  {selectedCases.map((c) => (
                    <tr key={c.case_id} style={{ borderBottom: '1px solid #F1F5F9' }}>
                      <td style={{ padding: '5px 8px' }}><code>{c.case_id}</code></td>
                      <td style={{ padding: '5px 8px' }}>{c.category}</td>
                      <td style={{ padding: '5px 8px', fontWeight: 700, color: c.passed ? '#16A34A' : '#DC2626' }}>
                        {c.passed ? 'PASS' : 'FAIL'}
                      </td>
                      <td style={{ padding: '5px 8px' }}>{c.execution_time_ms} ms</td>
                      <td style={{ padding: '5px 8px', color: '#64748B' }}>{c.failure_category || '-'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* Trace Explorer */}
      <div className="glass-card">
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 12, fontWeight: 700 }}>
          <Layers size={18} color="#2563EB" />
          <span>Workspace Trace Explorer ({traces.length})</span>
        </div>
        {traces.length === 0 ? (
          <div style={{ fontSize: '0.82rem', color: '#64748B' }}>
            No investigation traces recorded yet in this workspace.
          </div>
        ) : (
          <div style={{ overflowX: 'auto' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.78rem' }}>
              <thead>
                <tr style={{ textAlign: 'left', borderBottom: '1px solid #E2E8F0', color: '#64748B' }}>
                  <th style={{ padding: '6px 8px' }}>Trace / Run</th>
                  <th style={{ padding: '6px 8px' }}>Status</th>
                  <th style={{ padding: '6px 8px' }}>Model / Prompt</th>
                  <th style={{ padding: '6px 8px' }}>Duration</th>
                  <th style={{ padding: '6px 8px' }}>Tokens</th>
                  <th style={{ padding: '6px 8px' }}>Est. Cost</th>
                </tr>
              </thead>
              <tbody>
                {traces.map((t) => (
                  <tr key={t.trace_id} style={{ borderBottom: '1px solid #F1F5F9' }}>
                    <td style={{ padding: '6px 8px' }}>
                      <code>{t.trace_id}</code><br />
                      <span style={{ color: '#64748B' }}>{t.run_id}</span>
                    </td>
                    <td style={{ padding: '6px 8px', fontWeight: 700 }}>{t.final_status}</td>
                    <td style={{ padding: '6px 8px' }}>
                      {t.model_id}<br />
                      <span style={{ color: '#64748B' }}>{t.prompt_version}</span>
                    </td>
                    <td style={{ padding: '6px 8px' }}>{t.total_duration_ms} ms</td>
                    <td style={{ padding: '6px 8px' }}>
                      {t.tokens_available ? t.total_tokens : 'Unavailable'}
                    </td>
                    <td style={{ padding: '6px 8px' }}>
                      {t.estimated_cost_usd !== null ? `$${t.estimated_cost_usd.toFixed(6)}` : 'N/A'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};
