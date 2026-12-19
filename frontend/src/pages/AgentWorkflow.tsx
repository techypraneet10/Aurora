import React, { useEffect, useState } from 'react';
import {
  Send,
  Sparkles,
  AlertCircle,
  CheckCircle2,
  XCircle,
  FileSpreadsheet,
  FileText,
  ShieldCheck,
  Clock,
  GitBranch,
  AlertTriangle,
  History,
  Code2,
} from 'lucide-react';
import { AuroraChartViewer } from '../components/AuroraChartViewer';
import { EvidenceDrawer } from '../components/EvidenceDrawer';
import { apiService } from '../services/api';
import type { EvidenceRecordItem, HealthResponse, InvestigationReport, ServerAccessContext } from '../types';

interface AgentWorkflowProps {
  health: HealthResponse | null;
  initialQuery?: string;
  authContext?: ServerAccessContext | null;
}

const SUGGESTED_INVESTIGATIONS = [
  'Compare merchandise revenue across the last two complete calendar quarters available in the Olist dataset. Identify the five customer states that contributed most to the change and explain the findings with supporting evidence.',
  'Compare merchandise revenue by product category across two complete historical quarters and identify the categories contributing most to the change.',
  'What is the total merchandise revenue?',
  'Show our revenue performance.',
  'What is the net profit margin?',
];

const HISTORICAL_WINDOWS = [
  'Auto-detect from question',
  '2018 Q1 vs 2018 Q2 (Last two complete calendar quarters)',
  'Full historical dataset (2016-09 to 2018-10)',
];

export const AgentWorkflow: React.FC<AgentWorkflowProps> = ({ health: _health, initialQuery = '', authContext }) => {
  const canCreate = !authContext || authContext.permissions.includes('investigation:create');
  const canExport = !authContext || authContext.permissions.includes('report:export');
  const canInspectSql = !authContext || authContext.permissions.includes('sql:inspect');
  const [query, setQuery] = useState(
    initialQuery || SUGGESTED_INVESTIGATIONS[0]
  );
  const [timeWindowFilter, setTimeWindowFilter] = useState(HISTORICAL_WINDOWS[0]);
  const [isRunning, setIsRunning] = useState(false);
  const [activeRunId, setActiveRunId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [report, setReport] = useState<InvestigationReport | null>(null);
  const [selectedEvidence, setSelectedEvidence] = useState<EvidenceRecordItem | null>(null);
  const [clarificationSelection, setClarificationSelection] = useState<Record<string, string>>({});
  const [historyList, setHistoryList] = useState<any[]>([]);
  const [showSqlSteps, setShowSqlSteps] = useState(false);

  const loadHistory = async () => {
    try {
      const items = await apiService.listInvestigations(8);
      setHistoryList(items);
    } catch {
      // Ignore if endpoint unavailable
    }
  };

  useEffect(() => {
    loadHistory();
  }, []);

  const handleRunInvestigation = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (!query.trim() || isRunning) return;

    setIsRunning(true);
    setError(null);
    setSelectedEvidence(null);

    const clar: Record<string, any> = {};
    if (timeWindowFilter !== HISTORICAL_WINDOWS[0]) {
      clar.time_window = timeWindowFilter;
    }

    try {
      // Start in background so UI can poll real progress & support cancellation
      const started = await apiService.createInvestigation(query, clar, true);
      setActiveRunId(started.run_id);

      let done = false;
      while (!done) {
        await new Promise((r) => setTimeout(r, 700));
        const st = await apiService.getInvestigationStatus(started.run_id);
        if (['completed', 'partial', 'needs_clarification', 'denied', 'failed', 'cancelled'].includes(st.status)) {
          const full = await apiService.getInvestigationResult(started.run_id);
          setReport(full);
          if (full.clarification_questions?.length) {
            const defaults: Record<string, string> = {};
            for (const cq of full.clarification_questions) {
              defaults[cq.key] = cq.recommended || cq.options[0] || '';
            }
            setClarificationSelection(defaults);
          }
          done = true;
        }
      }
      await loadHistory();
    } catch (err: any) {
      setError(err.message || 'Investigation failed.');
    } finally {
      setIsRunning(false);
      setActiveRunId(null);
    }
  };

  const handleCancel = async () => {
    if (!activeRunId) return;
    try {
      await apiService.cancelInvestigation(activeRunId);
    } catch {
      // Ignore
    }
  };

  const handleSubmitClarification = async () => {
    if (!report?.run_id || isRunning) return;
    setIsRunning(true);
    setError(null);
    try {
      const updated = await apiService.clarifyInvestigation(report.run_id, clarificationSelection);
      setReport(updated);
      await loadHistory();
    } catch (err: any) {
      setError(err.message || 'Clarification submission failed.');
    } finally {
      setIsRunning(false);
    }
  };

  const handleLoadHistoricalRun = async (runId: string) => {
    try {
      const full = await apiService.getInvestigationResult(runId);
      setReport(full);
    } catch (err: any) {
      setError(err.message || 'Failed to load run.');
    }
  };

  const findEvidenceForClaim = (evidenceIds: string[], fallbackIndex = 0): EvidenceRecordItem | null => {
    if (!report?.evidence_records?.length) return null;
    if (evidenceIds?.length) {
      const found = report.evidence_records.find((e) => e.evidence_id === evidenceIds[0]);
      if (found) return found;
    }
    return report.evidence_records[fallbackIndex] || report.evidence_records[0];
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '22px' }}>
      {/* Question Composer */}
      <div className="glass-card">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '12px', flexWrap: 'wrap', gap: '10px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <Sparkles size={18} color="#2563EB" />
            <h2 style={{ fontSize: '1.2rem', color: '#0F172A', margin: 0 }}>
              Investigations — Multi-Step Analytical Workspace
            </h2>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <label style={{ fontSize: '0.78rem', color: '#64748B', fontWeight: 600 }}>Time Window:</label>
            <select
              value={timeWindowFilter}
              onChange={(e) => setTimeWindowFilter(e.target.value)}
              className="input-field"
              style={{ height: '32px', fontSize: '0.78rem', padding: '4px 8px' }}
            >
              {HISTORICAL_WINDOWS.map((w) => (
                <option key={w} value={w}>{w}</option>
              ))}
            </select>
          </div>
        </div>

        <form onSubmit={handleRunInvestigation} style={{ display: 'flex', gap: '10px', flexWrap: 'wrap' }}>
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Ask a multi-step business investigation question..."
            className="input-field"
            style={{ flex: 1, minWidth: '300px', height: '42px', fontSize: '0.9rem' }}
          />
          {!isRunning ? (
            <button
              type="submit"
              disabled={!canCreate}
              title={!canCreate ? 'Viewer role cannot execute new investigations' : undefined}
              className="btn btn-primary"
              style={{ height: '42px', padding: '0 18px', opacity: canCreate ? 1 : 0.5, cursor: canCreate ? 'pointer' : 'not-allowed' }}
            >
              <Send size={15} />
              <span>{canCreate ? 'Run Investigation' : 'Read-Only (Viewer)'}</span>
            </button>
          ) : (
            <button
              type="button"
              onClick={handleCancel}
              className="btn btn-secondary"
              style={{ height: '42px', padding: '0 18px', borderColor: '#FCA5A5', color: '#B91C1C' }}
            >
              <XCircle size={15} />
              <span>Cancel Run</span>
            </button>
          )}
        </form>

        {/* Suggested Investigations */}
        <div style={{ marginTop: '12px', display: 'flex', flexWrap: 'wrap', gap: '8px' }}>
          {SUGGESTED_INVESTIGATIONS.map((sq, idx) => (
            <button
              key={idx}
              type="button"
              onClick={() => setQuery(sq)}
              style={{
                fontSize: '0.75rem',
                padding: '5px 10px',
                borderRadius: '999px',
                background: '#F8FAFC',
                border: '1px solid #E2E8F0',
                color: '#334155',
                cursor: 'pointer',
                textAlign: 'left',
              }}
            >
              {sq.length > 78 ? sq.slice(0, 75) + '...' : sq}
            </button>
          ))}
        </div>
      </div>

      {error && (
        <div className="glass-card" style={{ borderColor: '#FECACA', background: '#FEF2F2', color: '#B91C1C', display: 'flex', gap: '10px', alignItems: 'center' }}>
          <AlertCircle size={18} />
          <span>{error}</span>
        </div>
      )}

      {/* Clarification Interface */}
      {report?.status === 'needs_clarification' && (
        <div className="glass-card" style={{ borderColor: '#FDE68A', background: '#FFFBEB' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '8px' }}>
            <AlertTriangle size={18} color="#D97706" />
            <h3 style={{ margin: 0, fontSize: '1.02rem', color: '#92400E' }}>Clarification Required</h3>
          </div>
          <p style={{ fontSize: '0.86rem', color: '#78350F', marginBottom: '12px' }}>{report.direct_answer}</p>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '12px', marginBottom: '14px' }}>
            {report.clarification_questions.map((cq) => (
              <div key={cq.key}>
                <div style={{ fontSize: '0.82rem', fontWeight: 600, color: '#0F172A', marginBottom: 4 }}>{cq.label}</div>
                <select
                  value={clarificationSelection[cq.key] || ''}
                  onChange={(e) => setClarificationSelection({ ...clarificationSelection, [cq.key]: e.target.value })}
                  className="input-field"
                  style={{ width: '100%', maxWidth: '540px', height: '36px' }}
                >
                  {cq.options.map((opt) => (
                    <option key={opt} value={opt}>{opt}</option>
                  ))}
                </select>
              </div>
            ))}
          </div>

          <button onClick={handleSubmitClarification} className="btn btn-primary" disabled={isRunning}>
            Submit Clarification & Continue
          </button>
        </div>
      )}

      {/* Investigation Monitor (9-Stage Pipeline + Plan) */}
      {report && (
        <div className="glass-card">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '12px', marginBottom: '14px' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '10px', flexWrap: 'wrap' }}>
              <GitBranch size={18} color="#2563EB" />
              <h3 style={{ margin: 0, fontSize: '1.05rem', color: '#0F172A' }}>
                9-Stage Investigation Monitor
              </h3>
              <span
                style={{
                  fontSize: '0.72rem',
                  padding: '3px 9px',
                  borderRadius: '999px',
                  background: report.status === 'completed' ? '#ECFDF5' : report.status === 'denied' ? '#FEF2F2' : '#FFFBEB',
                  color: report.status === 'completed' ? '#047857' : report.status === 'denied' ? '#B91C1C' : '#B45309',
                  fontWeight: 700,
                  textTransform: 'uppercase',
                }}
              >
                {report.status} ({report.execution_completeness})
              </span>
              <span style={{ fontSize: '0.75rem', color: '#64748B', fontFamily: 'var(--font-mono)' }}>
                {report.run_id} • {report.investigation_scope?.dialect?.toUpperCase()}
              </span>
            </div>

            <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
              {report.records?.length > 0 && canExport && (
                <>
                  <button
                    className="btn btn-secondary"
                    style={{ fontSize: '0.78rem', padding: '6px 10px' }}
                    onClick={() => apiService.exportInvestigation(report.run_id, 'csv')}
                  >
                    <FileSpreadsheet size={14} />
                    <span>Export CSV</span>
                  </button>
                  <button
                    className="btn btn-secondary"
                    style={{ fontSize: '0.78rem', padding: '6px 10px' }}
                    onClick={() => apiService.exportInvestigation(report.run_id, 'pdf')}
                  >
                    <FileText size={14} />
                    <span>Export PDF</span>
                  </button>
                </>
              )}
              {canInspectSql && (
                <button
                  className="btn btn-secondary"
                  style={{ fontSize: '0.78rem', padding: '6px 10px' }}
                  onClick={() => setShowSqlSteps(!showSqlSteps)}
                >
                  <Code2 size={14} />
                  <span>{showSqlSteps ? 'Hide SQL & Steps' : 'Inspect SQL & Steps'}</span>
                </button>
              )}
            </div>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(190px, 1fr))', gap: '8px' }}>
            {(report.stage_telemetry || []).map((st) => (
              <div
                key={st.stage_number}
                style={{
                  background: '#F8FAFC',
                  border: '1px solid #E2E8F0',
                  borderRadius: '6px',
                  padding: '8px 10px',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 3 }}>
                  <span style={{ fontSize: '0.74rem', fontWeight: 700, color: '#0F172A' }}>
                    {st.stage_number}. {st.stage_name}
                  </span>
                  <span style={{ fontSize: '0.68rem', color: st.status === 'completed' ? '#059669' : '#D97706', fontWeight: 700 }}>
                    {st.duration_ms}ms
                  </span>
                </div>
                <div style={{ fontSize: '0.72rem', color: '#475569' }}>{st.decision_summary}</div>
                {(st.retries > 0 || st.fallback_used) && (
                  <div style={{ fontSize: '0.68rem', color: '#B45309', marginTop: 3 }}>
                    Retries: {st.retries} • Fallback: {st.fallback_used ? 'Yes' : 'No'}
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Results Dashboard */}
      {report && report.status !== 'needs_clarification' && (
        <>
          <div className="glass-card" style={{ borderColor: '#BFDBFE', background: '#F8FAFF' }}>
            <div style={{ fontSize: '0.74rem', fontWeight: 700, color: '#2563EB', textTransform: 'uppercase', marginBottom: 4 }}>
              Direct Answer & Scope (Dataset v{report.investigation_scope?.dataset_version} • Catalog v{report.investigation_scope?.catalog_version})
            </div>
            <p style={{ fontSize: '0.96rem', fontWeight: 600, color: '#0F172A', margin: 0, lineHeight: 1.5 }}>
              {report.direct_answer}
            </p>
          </div>

          {/* Clickable KPI Cards */}
          {report.kpi_cards?.length > 0 && (
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '12px' }}>
              {report.kpi_cards.map((kpi, idx) => (
                <button
                  key={idx}
                  onClick={() => setSelectedEvidence(findEvidenceForClaim([], idx))}
                  className="glass-card"
                  style={{ textAlign: 'left', cursor: 'pointer', borderColor: '#E2E8F0' }}
                >
                  <div style={{ fontSize: '0.72rem', color: '#64748B', fontWeight: 700, textTransform: 'uppercase', marginBottom: 4 }}>
                    {kpi.label}
                  </div>
                  <div style={{ fontSize: '1.25rem', fontWeight: 800, color: '#0F172A' }}>{kpi.value}</div>
                  <div style={{ fontSize: '0.72rem', color: '#2563EB', marginTop: 4, display: 'flex', alignItems: 'center', gap: 4 }}>
                    <ShieldCheck size={12} /> Inspect Evidence
                  </div>
                </button>
              ))}
            </div>
          )}

          {/* Charts */}
          {report.chart_configs?.length > 0 && (
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(460px, 1fr))', gap: '16px' }}>
              {report.chart_configs.map((cfg, idx) => (
                <AuroraChartViewer key={idx} config={cfg} />
              ))}
            </div>
          )}

          {/* Contribution Analysis Table */}
          {report.contribution_analysis && (
            <div className="glass-card">
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '12px', flexWrap: 'wrap', gap: 8 }}>
                <div>
                  <h3 style={{ margin: 0, fontSize: '1.05rem', color: '#0F172A' }}>
                    Top Contributors ({report.contribution_analysis.previous_period} → {report.contribution_analysis.current_period})
                  </h3>
                  <div style={{ fontSize: '0.78rem', color: '#64748B' }}>
                    {report.contribution_analysis.ranking_rule} • Reconciled: {report.contribution_analysis.reconciled ? 'Yes' : 'No'} (Delta: R$ {report.contribution_analysis.reconciliation_delta.toFixed(2)})
                  </div>
                </div>
              </div>
              <div className="data-table-container">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>{report.contribution_analysis.dimension}</th>
                      <th>{report.contribution_analysis.previous_period}</th>
                      <th>{report.contribution_analysis.current_period}</th>
                      <th>Absolute Change</th>
                      <th>% Change</th>
                      <th>Share of Net Change</th>
                      <th>Evidence</th>
                    </tr>
                  </thead>
                  <tbody>
                    {report.contribution_analysis.top_contributors.map((row) => (
                      <tr key={row.group}>
                        <td><strong>{row.group}</strong></td>
                        <td>R$ {row.previous_value.toLocaleString(undefined, { minimumFractionDigits: 2 })}</td>
                        <td>R$ {row.current_value.toLocaleString(undefined, { minimumFractionDigits: 2 })}</td>
                        <td style={{ color: row.absolute_change < 0 ? '#DC2626' : '#059669', fontWeight: 600 }}>
                          R$ {row.absolute_change.toLocaleString(undefined, { minimumFractionDigits: 2 })}
                        </td>
                        <td>{row.pct_change !== null && row.pct_change !== undefined ? `${row.pct_change.toFixed(2)}%` : 'N/A'}</td>
                        <td>{row.contribution_to_net_change_pct !== null && row.contribution_to_net_change_pct !== undefined ? `${row.contribution_to_net_change_pct.toFixed(2)}%` : 'N/A'}</td>
                        <td>
                          <button
                            className="btn btn-secondary"
                            style={{ padding: '3px 8px', fontSize: '0.72rem' }}
                            onClick={() => {
                              const ev = report.evidence_records.find((e) => e.source_cell.includes(`[${row.group}]`));
                              if (ev) setSelectedEvidence(ev);
                            }}
                          >
                            View
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* Evidence-Linked Insights & Data Limitations */}
          {report.insights && (
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(340px, 1fr))', gap: '16px' }}>
              <div className="glass-card">
                <h3 style={{ fontSize: '0.98rem', color: '#0F172A', marginBottom: '10px', display: 'flex', alignItems: 'center', gap: 6 }}>
                  <CheckCircle2 size={16} color="#059669" /> Verified Empirical Findings
                </h3>
                <ul style={{ margin: 0, paddingLeft: '18px', display: 'flex', flexDirection: 'column', gap: '8px', fontSize: '0.84rem' }}>
                  {report.insights.verified_findings.map((vf, i) => (
                    <li key={i}>
                      <span>{vf.claim} </span>
                      <button
                        type="button"
                        onClick={() => setSelectedEvidence(findEvidenceForClaim(vf.evidence_ids, i))}
                        style={{
                          background: 'none',
                          border: 'none',
                          color: '#2563EB',
                          cursor: 'pointer',
                          fontSize: '0.76rem',
                          fontWeight: 600,
                          padding: 0,
                        }}
                      >
                        [Evidence]
                      </button>
                    </li>
                  ))}
                </ul>
              </div>

              <div className="glass-card">
                <h3 style={{ fontSize: '0.98rem', color: '#0F172A', marginBottom: '10px', display: 'flex', alignItems: 'center', gap: 6 }}>
                  <AlertTriangle size={16} color="#D97706" /> Recommendations & Limitations
                </h3>
                <ul style={{ margin: 0, paddingLeft: '18px', display: 'flex', flexDirection: 'column', gap: '6px', fontSize: '0.84rem', color: '#334155' }}>
                  {report.insights.business_recommendations.map((rec, i) => (
                    <li key={`rec-${i}`}>{rec}</li>
                  ))}
                  {report.data_quality_warnings.map((w, i) => (
                    <li key={`dq-${i}`} style={{ color: '#B45309' }}>{w}</li>
                  ))}
                </ul>
              </div>
            </div>
          )}

          {/* SQL & Step Inspection */}
          {showSqlSteps && (
            <div className="glass-card">
              <h3 style={{ fontSize: '1rem', color: '#0F172A', marginBottom: '10px' }}>Executed Investigation Steps & SQL</h3>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                {Object.entries(report.step_results || {}).map(([sid, sres]: [string, any]) => (
                  <div key={sid} style={{ background: '#F8FAFC', border: '1px solid #E2E8F0', borderRadius: '6px', padding: '10px' }}>
                    <div style={{ fontSize: '0.8rem', fontWeight: 700, color: '#0F172A', marginBottom: 4 }}>
                      {sid} • status={sres.status} • source={sres.sql_source} • rows={sres.row_count} • {sres.execution_time_ms}ms
                    </div>
                    {sres.sql && (
                      <pre style={{ margin: 0, padding: '8px', background: '#0F172A', color: '#E2E8F0', borderRadius: '4px', fontSize: '0.74rem', overflowX: 'auto' }}>
                        {sres.sql}
                      </pre>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}
        </>
      )}

      {/* Investigation History */}
      {historyList.length > 0 && (
        <div className="glass-card">
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '10px' }}>
            <History size={16} color="#2563EB" />
            <h3 style={{ margin: 0, fontSize: '0.98rem', color: '#101828' }}>Recent Investigations</h3>
          </div>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px' }}>
            {historyList.map((h) => (
              <button
                key={h.run_id}
                onClick={() => handleLoadHistoricalRun(h.run_id)}
                className="btn btn-secondary"
                style={{ fontSize: '0.76rem', padding: '6px 10px' }}
              >
                <Clock size={12} />
                <span>{h.question.length > 48 ? h.question.slice(0, 45) + '...' : h.question}</span>
                <span style={{ color: '#2563EB', fontWeight: 700 }}>({h.status})</span>
              </button>
            ))}
          </div>
        </div>
      )}

      <EvidenceDrawer evidence={selectedEvidence} onClose={() => setSelectedEvidence(null)} />
    </div>
  );
};
