import React from 'react';
import { RefreshCw, Database, Menu } from 'lucide-react';
import type { HealthResponse } from '../types';

interface HeaderProps {
  pageTitle: string;
  workspaceName?: string;
  health: HealthResponse | null;
  loading: boolean;
  onRefresh: () => void;
  onOpenMobileMenu?: () => void;
}

export const Header: React.FC<HeaderProps> = ({
  pageTitle,
  workspaceName,
  health,
  loading,
  onRefresh,
  onOpenMobileMenu,
}) => {
  const isHealthy = health?.status === 'healthy';
  const isDbReady = health?.database?.connected;

  return (
    <header className="app-header" style={{ backgroundColor: '#FFFFFF', borderBottom: '1px solid #E2E8F0' }}>
      <div className="header-left" style={{ display: 'flex', alignItems: 'center', gap: 10, minWidth: 0 }}>
        {onOpenMobileMenu && (
          <button
            type="button"
            className="icon-btn mobile-menu-btn"
            onClick={onOpenMobileMenu}
            aria-label="Open navigation menu"
            style={{ width: 34, height: 34, flexShrink: 0 }}
          >
            <Menu size={18} />
          </button>
        )}
        <div style={{ minWidth: 0 }}>
          <h1
            className="page-title"
            style={{
              fontSize: '1.05rem',
              fontWeight: 700,
              color: '#101828',
              whiteSpace: 'nowrap',
              overflow: 'hidden',
              textOverflow: 'ellipsis',
            }}
          >
            {pageTitle}
          </h1>
        </div>
        {workspaceName && (
          <span
            className="header-status-hide-sm"
            style={{
              fontSize: '0.73rem',
              fontWeight: 600,
              color: '#64748B',
              backgroundColor: '#F8FAFC',
              border: '1px solid #E2E8F0',
              borderRadius: 9999,
              padding: '2px 10px',
              whiteSpace: 'nowrap',
            }}
          >
            {workspaceName}
          </span>
        )}
      </div>

      <div className="header-actions" style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
        {health && (
          <div className="header-status-hide-sm" style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <div
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: 6,
                padding: '4px 10px',
                borderRadius: 9999,
                fontSize: '0.73rem',
                fontWeight: 600,
                backgroundColor: isHealthy ? '#F0FDF4' : '#FEF2F2',
                color: isHealthy ? '#16A34A' : '#DC2626',
                border: `1px solid ${isHealthy ? '#BBF7D0' : '#FECACA'}`,
              }}
              title={isHealthy ? 'Backend service connected' : 'Backend service degraded'}
            >
              <span
                style={{
                  width: 6,
                  height: 6,
                  borderRadius: '50%',
                  backgroundColor: isHealthy ? '#16A34A' : '#DC2626',
                }}
              />
              <span>{isHealthy ? 'Connected' : 'Degraded'}</span>
            </div>

            <div
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: 6,
                padding: '4px 10px',
                borderRadius: 9999,
                fontSize: '0.73rem',
                fontWeight: 600,
                backgroundColor: isDbReady ? '#EFF6FF' : '#FEF2F2',
                color: isDbReady ? '#1D4ED8' : '#DC2626',
                border: `1px solid ${isDbReady ? '#BFDBFE' : '#FECACA'}`,
              }}
              title={
                isDbReady
                  ? `${health.database.dialect === 'postgresql' ? 'PostgreSQL' : 'SQLite'} (${(health.dataset.record_count || 0).toLocaleString()} records)`
                  : 'Database offline'
              }
            >
              <Database size={12} color={isDbReady ? '#2563EB' : '#DC2626'} />
              <span className="tabular-nums">
                {isDbReady
                  ? `${health.database.dialect === 'postgresql' ? 'PostgreSQL' : 'SQLite'} · ${((health.dataset.record_count || 0) / 1000000).toFixed(2)}M`
                  : 'DB Offline'}
              </span>
            </div>
          </div>
        )}

        <button
          type="button"
          className="icon-btn"
          onClick={onRefresh}
          disabled={loading}
          aria-label="Refresh workspace data"
          title="Refresh workspace data"
          style={{ width: 32, height: 32 }}
        >
          <RefreshCw size={14} className={loading ? 'aurora-spinner' : ''} />
        </button>
      </div>
    </header>
  );
};
