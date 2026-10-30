import React from 'react';
import { Sliders, KeyRound, Database, Server, CheckCircle2, AlertTriangle, ShieldCheck } from 'lucide-react';
import type { HealthResponse } from '../types';

interface SettingsPageProps {
  health: HealthResponse | null;
}

export const SettingsPage: React.FC<SettingsPageProps> = ({ health }) => {
  const isGeminiReady = health?.gemini?.configured;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '28px' }}>
      {/* Overview Card */}
      <div className="glass-card">
        <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '8px' }}>
          <Sliders size={20} color="var(--aurora-cyan)" />
          <h2 style={{ fontSize: '1.35rem' }}>System Diagnostics & Environment Configuration</h2>
        </div>
        <p style={{ color: 'var(--text-secondary)', fontSize: '0.9rem' }}>
          Real-time environment telemetry, SQLite persistence status, and Google Gemini backend credentials inspection.
        </p>
      </div>

      {/* Security Architecture Callout */}
      <div
        className="glass-card"
        style={{
          border: '1px solid rgba(0, 245, 160, 0.3)',
          background: 'rgba(0, 245, 160, 0.04)',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '6px' }}>
          <ShieldCheck size={20} color="var(--aurora-emerald)" />
          <h3 style={{ fontSize: '1.05rem', color: 'var(--aurora-emerald)' }}>
            Zero Client-Side Secret Exposure Architecture
          </h3>
        </div>
        <p style={{ fontSize: '0.86rem', color: 'var(--text-secondary)', lineHeight: 1.5 }}>
          All LLM authentication tokens, including <code>GEMINI_API_KEY</code>, reside exclusively within
          the server-side Python runtime (loaded via <code>backend/.env</code>).
          The React single-page frontend communicates solely through authenticated FastAPI endpoints.
        </p>
      </div>

      {/* Gemini Integration Status Card */}
      <div className="glass-card">
        <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '16px' }}>
          <KeyRound size={18} color={isGeminiReady ? 'var(--aurora-cyan)' : 'var(--aurora-amber)'} />
          <h3 style={{ fontSize: '1.15rem' }}>Google Gemini Autonomous LLM Configuration</h3>
        </div>

        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: '12px',
            padding: '16px',
            borderRadius: 'var(--radius-md)',
            background: isGeminiReady ? 'rgba(0, 242, 254, 0.05)' : 'rgba(246, 211, 101, 0.05)',
            border: `1px solid ${isGeminiReady ? 'rgba(0, 242, 254, 0.25)' : 'rgba(246, 211, 101, 0.25)'}`,
            marginBottom: '18px',
          }}
        >
          {isGeminiReady ? (
            <CheckCircle2 size={24} color="var(--aurora-cyan)" />
          ) : (
            <AlertTriangle size={24} color="var(--aurora-amber)" />
          )}
          <div>
            <div style={{ fontWeight: 600, color: isGeminiReady ? 'var(--aurora-cyan)' : 'var(--aurora-amber)' }}>
              {isGeminiReady ? 'Gemini API Active & Authenticated' : 'GEMINI_API_KEY Missing in backend/.env'}
            </div>
            <div style={{ fontSize: '0.84rem', color: 'var(--text-secondary)', marginTop: 2 }}>
              {health?.gemini?.status_message}
            </div>
          </div>
        </div>

        <div style={{ fontSize: '0.86rem', color: 'var(--text-secondary)', lineHeight: 1.6 }}>
          <strong>How to activate live Gemini reasoning:</strong>
          <ol style={{ marginLeft: '22px', marginTop: '6px' }}>
            <li>
              Obtain your free Gemini API key from{' '}
              <a
                href="https://aistudio.google.com/"
                target="_blank"
                rel="noreferrer"
                style={{ color: 'var(--aurora-cyan)', textDecoration: 'underline' }}
              >
                Google AI Studio
              </a>.
            </li>
            <li>
              Open <code>backend/.env</code> in your editor.
            </li>
            <li>
              Set: <code>GEMINI_API_KEY=AIzaSy...</code>
            </li>
            <li>
              Model setting: <code>GEMINI_MODEL=gemini-2.5-flash</code>
            </li>
            <li>
              Restart the backend or reload this diagnostic panel.
            </li>
          </ol>
        </div>
      </div>

      {/* Diagnostics Grid */}
      <div className="charts-grid">
        {/* Backend & Environment */}
        <div className="glass-card">
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '14px' }}>
            <Server size={18} color="var(--aurora-blue)" />
            <h3 style={{ fontSize: '1.05rem' }}>Runtime & Server Diagnostics</h3>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '10px', fontSize: '0.86rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', borderBottom: '1px solid var(--border-subtle)', paddingBottom: 6 }}>
              <span style={{ color: 'var(--text-secondary)' }}>Project:</span>
              <span style={{ fontWeight: 600 }}>{health?.project || 'AURORA'}</span>
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between', borderBottom: '1px solid var(--border-subtle)', paddingBottom: 6 }}>
              <span style={{ color: 'var(--text-secondary)' }}>Version:</span>
              <span>v{health?.version || '0.1.0'}</span>
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between', borderBottom: '1px solid var(--border-subtle)', paddingBottom: 6 }}>
              <span style={{ color: 'var(--text-secondary)' }}>Python Runtime:</span>
              <span>{health?.system.python_version || 'Python 3.11'}</span>
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between', borderBottom: '1px solid var(--border-subtle)', paddingBottom: 6 }}>
              <span style={{ color: 'var(--text-secondary)' }}>Operating Platform:</span>
              <span>{health?.system.os_platform || 'Windows'}</span>
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between' }}>
              <span style={{ color: 'var(--text-secondary)' }}>Environment:</span>
              <span style={{ color: 'var(--aurora-cyan)', fontWeight: 600 }}>{health?.environment || 'development'}</span>
            </div>
          </div>
        </div>

        {/* Database & Storage */}
        <div className="glass-card">
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '14px' }}>
            <Database size={18} color="var(--aurora-violet)" />
            <h3 style={{ fontSize: '1.05rem' }}>Database & Storage Diagnostics</h3>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '10px', fontSize: '0.86rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', borderBottom: '1px solid var(--border-subtle)', paddingBottom: 6 }}>
              <span style={{ color: 'var(--text-secondary)' }}>Database Driver:</span>
              <span>{health?.database.dialect || 'sqlite+aiosqlite'}</span>
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between', borderBottom: '1px solid var(--border-subtle)', paddingBottom: 6 }}>
              <span style={{ color: 'var(--text-secondary)' }}>Connection Status:</span>
              <span style={{ color: 'var(--aurora-emerald)', fontWeight: 600 }}>
                {health?.database.connected ? 'Operational' : 'Disconnected'}
              </span>
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between', borderBottom: '1px solid var(--border-subtle)', paddingBottom: 6 }}>
              <span style={{ color: 'var(--text-secondary)' }}>Olist Data Directory:</span>
              <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.78rem' }}>backend/data/olist</span>
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between' }}>
              <span style={{ color: 'var(--text-secondary)' }}>Indexed Sample Records:</span>
              <span style={{ fontWeight: 600 }}>{health?.dataset.record_count || 0}</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
