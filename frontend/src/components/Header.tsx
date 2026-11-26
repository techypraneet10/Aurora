import React from 'react';
import { RefreshCw, Database, Sparkles } from 'lucide-react';
import type { HealthResponse } from '../types';

interface HeaderProps {
  pageTitle: string;
  health: HealthResponse | null;
  loading: boolean;
  onRefresh: () => void;
}

export const Header: React.FC<HeaderProps> = ({ pageTitle, health, loading, onRefresh }) => {
  const isHealthy = health?.status === 'healthy';
  const isDbReady = health?.database?.connected;
  const isGeminiReady = health?.gemini?.configured;
  const modelName = health?.gemini?.model || 'Gemini 3.5';

  return (
    <header className="app-header">
      <div className="header-left">
        <h1 className="page-title">
          <span>{pageTitle}</span>
        </h1>
      </div>

      <div className="header-actions">
        {/* Compact Integrated System Status Strip in Clean Light Mode */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          {/* API Health */}
          <div
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '6px',
              padding: '4px 10px',
              borderRadius: '999px',
              fontSize: '0.74rem',
              fontWeight: 600,
              backgroundColor: isHealthy ? '#ECFDF5' : '#FEF2F2',
              color: isHealthy ? '#047857' : '#B91C1C',
              border: `1px solid ${isHealthy ? '#A7F3D0' : '#FECACA'}`,
            }}
            title={isHealthy ? 'FastAPI Backend Online' : 'Backend Degraded'}
          >
            <span
              style={{
                width: 6,
                height: 6,
                borderRadius: '50%',
                backgroundColor: isHealthy ? '#059669' : '#DC2626',
              }}
              className={isHealthy ? 'pulsing' : ''}
            />
            <span>API Online</span>
          </div>

          {/* SQLite DB */}
          <div
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '6px',
              padding: '4px 10px',
              borderRadius: '999px',
              fontSize: '0.74rem',
              fontWeight: 600,
              backgroundColor: isDbReady ? '#EFF6FF' : '#FEF2F2',
              color: isDbReady ? '#1D4ED8' : '#B91C1C',
              border: `1px solid ${isDbReady ? '#BFDBFE' : '#FECACA'}`,
            }}
            title={isDbReady ? 'SQLite Connected (mode=ro, 1.55M rows)' : 'Database Offline'}
          >
            <Database size={12} color={isDbReady ? '#2563EB' : '#DC2626'} />
            <span>{isDbReady ? 'SQLite (1.55M)' : 'DB Offline'}</span>
          </div>

          {/* Gemini Model */}
          <div
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '6px',
              padding: '4px 10px',
              borderRadius: '999px',
              fontSize: '0.74rem',
              fontWeight: 600,
              backgroundColor: isGeminiReady ? '#F5F3FF' : '#FFFBEB',
              color: isGeminiReady ? '#6D28D9' : '#B45309',
              border: `1px solid ${isGeminiReady ? '#DDD6FE' : '#FDE68A'}`,
            }}
            title={isGeminiReady ? `Google Gemini Autonomous Reasoning Active (${modelName})` : 'Gemini Key Missing'}
          >
            <Sparkles size={12} color={isGeminiReady ? '#7C3AED' : '#D97706'} />
            <span>{isGeminiReady ? modelName.replace('gemini-', '') : 'No Key'}</span>
          </div>
        </div>

        {/* Minimal Refresh Icon Button */}
        <button
          className="icon-btn"
          onClick={onRefresh}
          disabled={loading}
          title="Refresh health and telemetry"
          style={{ width: 30, height: 30 }}
        >
          <RefreshCw size={13} className={loading ? 'spinning' : ''} />
        </button>
      </div>
    </header>
  );
};
