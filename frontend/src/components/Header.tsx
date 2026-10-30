import React from 'react';
import { RefreshCw, Database, Sparkles, Activity } from 'lucide-react';
import type { HealthResponse } from '../types';

interface HeaderProps {
  pageTitle: string;
  health: HealthResponse | null;
  loading: boolean;
  onRefresh: () => void;
}

export const Header: React.FC<HeaderProps> = ({ pageTitle, health, loading, onRefresh }) => {
  const isHealthy = health?.status === 'healthy';
  const isGeminiReady = health?.gemini?.configured;

  return (
    <header className="app-header">
      <div className="header-left">
        <h1 className="page-title">
          <span>{pageTitle}</span>
        </h1>
      </div>

      <div className="header-actions">
        {/* Backend Connectivity Status */}
        <div className="status-pill" title={health ? `Backend ${health.environment} environment` : 'Connecting...'}>
          <span
            className={`status-dot pulsing ${
              health ? (isHealthy ? 'healthy' : 'degraded') : 'offline'
            }`}
          />
          <Activity size={14} color="var(--text-muted)" />
          <span>
            {health ? (isHealthy ? 'Core API Online' : 'Core API Degraded') : 'Connecting API...'}
          </span>
        </div>

        {/* Database Status */}
        <div className="status-pill" title={`Driver: ${health?.database?.dialect || 'sqlite'}`}>
          <Database size={14} color="var(--aurora-blue)" />
          <span>
            {health?.database?.connected ? 'SQLite Ready' : 'Database Offline'}
          </span>
        </div>

        {/* Gemini Backend Status */}
        <div
          className="status-pill"
          style={{
            borderColor: isGeminiReady ? 'rgba(0, 242, 254, 0.4)' : 'rgba(246, 211, 101, 0.4)',
            background: isGeminiReady ? 'rgba(0, 242, 254, 0.08)' : 'rgba(246, 211, 101, 0.08)',
          }}
          title={health?.gemini?.status_message || 'Gemini status'}
        >
          <Sparkles size={14} color={isGeminiReady ? 'var(--aurora-cyan)' : 'var(--aurora-amber)'} />
          <span style={{ color: isGeminiReady ? 'var(--aurora-cyan)' : 'var(--aurora-amber)' }}>
            {isGeminiReady ? `Gemini Active (${health?.gemini.model})` : 'Gemini Key Missing in .env'}
          </span>
        </div>

        {/* Refresh Diagnostics */}
        <button
          className="btn btn-secondary"
          onClick={onRefresh}
          disabled={loading}
          title="Refresh diagnostics"
          style={{ padding: '8px 12px' }}
        >
          <RefreshCw size={15} className={loading ? 'spinning' : ''} />
          <span>Refresh</span>
        </button>
      </div>
    </header>
  );
};
