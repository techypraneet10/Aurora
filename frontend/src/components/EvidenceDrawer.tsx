import React from 'react';
import { X, ShieldCheck, Database, Clock, Code2 } from 'lucide-react';
import type { EvidenceRecordItem } from '../types';

interface EvidenceDrawerProps {
  evidence: EvidenceRecordItem | null;
  onClose: () => void;
}

export const EvidenceDrawer: React.FC<EvidenceDrawerProps> = ({ evidence, onClose }) => {
  if (!evidence) return null;

  return (
    <div
      role="dialog"
      aria-label="Evidence Provenance Drawer"
      style={{
        position: 'fixed',
        top: 0,
        right: 0,
        width: 'min(480px, 95vw)',
        height: '100vh',
        background: '#FFFFFF',
        borderLeft: '1px solid #E2E8F0',
        boxShadow: '-8px 0 30px rgba(15, 23, 42, 0.12)',
        zIndex: 1000,
        display: 'flex',
        flexDirection: 'column',
      }}
    >
      <div
        style={{
          padding: '18px 20px',
          borderBottom: '1px solid #E2E8F0',
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          background: '#F8FAFC',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          <ShieldCheck size={18} color="#2563EB" />
          <div>
            <div style={{ fontWeight: 700, fontSize: '0.98rem', color: '#0F172A' }}>
              Evidence Provenance
            </div>
            <div style={{ fontSize: '0.74rem', color: '#64748B', fontFamily: 'var(--font-mono)' }}>
              {evidence.evidence_id} • {evidence.step_id}
            </div>
          </div>
        </div>
        <button
          onClick={onClose}
          className="btn btn-secondary"
          style={{ padding: '6px 8px' }}
          aria-label="Close Evidence Drawer"
        >
          <X size={16} />
        </button>
      </div>

      <div style={{ padding: '18px 20px', overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: '14px', fontSize: '0.84rem' }}>
        <div style={{ background: '#EFF6FF', border: '1px solid #BFDBFE', borderRadius: '8px', padding: '12px' }}>
          <div style={{ fontSize: '0.72rem', fontWeight: 700, color: '#1D4ED8', textTransform: 'uppercase', marginBottom: 4 }}>
            Metric & Version
          </div>
          <div style={{ fontWeight: 700, color: '#0F172A' }}>
            {evidence.metric_id} (v{evidence.metric_version}) • Unit: {evidence.unit}
          </div>
          <div style={{ fontSize: '0.78rem', color: '#334155', marginTop: 4 }}>
            Method: <code>{evidence.calculation_method}</code>
          </div>
        </div>

        <div style={{ background: '#F8FAFC', border: '1px solid #E2E8F0', borderRadius: '8px', padding: '12px' }}>
          <div style={{ fontSize: '0.72rem', fontWeight: 700, color: '#475569', textTransform: 'uppercase', marginBottom: 4 }}>
            Source Result Cell
          </div>
          <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.78rem', color: '#0F172A', marginBottom: 6 }}>
            {evidence.source_cell}
          </div>
          <pre
            style={{
              margin: 0,
              padding: '8px',
              background: '#FFFFFF',
              border: '1px solid #E2E8F0',
              borderRadius: '6px',
              fontSize: '0.76rem',
              overflowX: 'auto',
              color: '#0F172A',
            }}
          >
            {JSON.stringify(evidence.source_value, null, 2)}
          </pre>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '10px' }}>
          <div style={{ background: '#F8FAFC', border: '1px solid #E2E8F0', borderRadius: '6px', padding: '10px' }}>
            <div style={{ fontSize: '0.7rem', color: '#64748B', fontWeight: 600 }}>RUN / RESULT ID</div>
            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', color: '#0F172A' }}>
              {evidence.run_id} / {evidence.result_id}
            </div>
          </div>
          <div style={{ background: '#F8FAFC', border: '1px solid #E2E8F0', borderRadius: '6px', padding: '10px' }}>
            <div style={{ fontSize: '0.7rem', color: '#64748B', fontWeight: 600 }}>DATASET / CATALOG</div>
            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', color: '#0F172A' }}>
              v{evidence.dataset_version} / v{evidence.catalog_version}
            </div>
          </div>
        </div>

        {(evidence.time_period || evidence.comparison_period) && (
          <div style={{ background: '#F8FAFC', border: '1px solid #E2E8F0', borderRadius: '6px', padding: '10px' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '0.72rem', color: '#64748B', fontWeight: 600 }}>
              <Clock size={13} /> TIME WINDOWS
            </div>
            <div style={{ fontSize: '0.8rem', color: '#0F172A', marginTop: 4 }}>
              Period: <strong>{evidence.time_period || 'N/A'}</strong>
              {evidence.comparison_period && <> • Comparison: <strong>{evidence.comparison_period}</strong></>}
            </div>
          </div>
        )}

        <div style={{ background: '#F8FAFC', border: '1px solid #E2E8F0', borderRadius: '6px', padding: '10px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '0.72rem', color: '#64748B', fontWeight: 600, marginBottom: 4 }}>
            <Database size={13} /> APPLIED FILTERS & TIMESTAMP
          </div>
          <pre style={{ margin: 0, fontSize: '0.74rem', overflowX: 'auto', color: '#334155' }}>
            {JSON.stringify(evidence.applied_filters || {}, null, 2)}
          </pre>
          <div style={{ fontSize: '0.72rem', color: '#64748B', marginTop: 6 }}>
            Executed at: {evidence.executed_at}
          </div>
        </div>

        {evidence.sql_statement && (
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '0.72rem', color: '#64748B', fontWeight: 600, marginBottom: 4 }}>
              <Code2 size={13} /> EXECUTED SQL
            </div>
            <pre
              style={{
                margin: 0,
                padding: '10px',
                background: '#0F172A',
                color: '#E2E8F0',
                borderRadius: '6px',
                fontSize: '0.74rem',
                overflowX: 'auto',
              }}
            >
              {evidence.sql_statement}
            </pre>
          </div>
        )}
      </div>
    </div>
  );
};
