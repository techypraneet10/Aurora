import React, { useState } from 'react';
import { AlertCircle, CheckCircle2, Loader2, LogOut, Shield } from 'lucide-react';
import { AuthSplitLayout } from './AuthSplitLayout';
import type { WorkspaceOption } from '../types';

interface WorkspaceSelectorProps {
  workspaces: WorkspaceOption[];
  currentWorkspaceId?: string;
  onSelect: (workspaceId: string) => Promise<void>;
  onLogout: () => Promise<void>;
}

export const WorkspaceSelector: React.FC<WorkspaceSelectorProps> = ({
  workspaces,
  currentWorkspaceId,
  onSelect,
  onLogout,
}) => {
  const [selectedId, setSelectedId] = useState<string>(
    currentWorkspaceId || workspaces[0]?.workspace_id || ''
  );
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleContinue = async () => {
    if (!selectedId || loading) return;
    setLoading(true);
    setError(null);
    try {
      await onSelect(selectedId);
    } catch {
      setError('Unable to enter the selected workspace. Please try another or sign out.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthSplitLayout
      heading="Choose your workspace"
      subtitle="Select an authorized workspace to continue."
      ariaLabel="Workspace selection"
    >
      {error && (
        <div
          role="alert"
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: 10,
            padding: '10px 13px',
            backgroundColor: '#FEF2F2',
            border: '1px solid #FECACA',
            borderRadius: 9,
            color: '#DC2626',
            fontSize: '0.84rem',
            marginBottom: 14,
          }}
        >
          <AlertCircle size={16} style={{ flexShrink: 0 }} />
          <span>{error}</span>
        </div>
      )}

      {workspaces.length === 0 ? (
        <div
          role="alert"
          style={{
            padding: 20,
            border: '1px solid #E2E8F0',
            borderRadius: 10,
            backgroundColor: '#F8FAFC',
            textAlign: 'center',
          }}
        >
          <p style={{ fontSize: '0.9rem', color: '#101828', fontWeight: 600, marginBottom: 6 }}>
            No authorized workspaces available
          </p>
          <p style={{ fontSize: '0.84rem', color: '#64748B', marginBottom: 16 }}>
            Contact your workspace administrator to request membership access.
          </p>
          <button type="button" onClick={onLogout} className="aurora-btn-secondary" style={{ height: 44 }}>
            <LogOut size={15} />
            <span>Sign out</span>
          </button>
        </div>
      ) : (
        <>
          <div role="radiogroup" aria-label="Authorized workspaces" style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            {workspaces.map((ws) => {
              const isSelected = ws.workspace_id === selectedId;
              return (
                <button
                  key={ws.workspace_id}
                  type="button"
                  role="radio"
                  aria-checked={isSelected}
                  onClick={() => setSelectedId(ws.workspace_id)}
                  style={{
                    width: '100%',
                    textAlign: 'left',
                    padding: '12px 14px',
                    borderRadius: 10,
                    border: isSelected ? '2px solid #2563EB' : '1px solid #E2E8F0',
                    backgroundColor: isSelected ? '#EFF6FF' : '#FFFFFF',
                    cursor: 'pointer',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    gap: 12,
                    transition: 'border-color 150ms ease, background-color 150ms ease',
                  }}
                >
                  <div>
                    <div style={{ fontSize: '0.94rem', fontWeight: 600, color: '#101828' }}>
                      {ws.name}
                    </div>
                    <div style={{ fontSize: '0.8rem', color: '#64748B', marginTop: 2 }}>
                      /{ws.slug}
                    </div>
                  </div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                    <span
                      style={{
                        display: 'inline-flex',
                        alignItems: 'center',
                        gap: 4,
                        padding: '3px 9px',
                        borderRadius: 9999,
                        fontSize: '0.73rem',
                        fontWeight: 600,
                        textTransform: 'capitalize',
                        backgroundColor: isSelected ? '#DBEAFE' : '#F1F5F9',
                        color: isSelected ? '#1D4ED8' : '#475569',
                      }}
                    >
                      <Shield size={11} />
                      {ws.role}
                    </span>
                    {isSelected && <CheckCircle2 size={18} color="#2563EB" />}
                  </div>
                </button>
              );
            })}
          </div>

          <button
            type="button"
            onClick={handleContinue}
            disabled={!selectedId || loading}
            className="aurora-btn-primary"
            style={{ width: '100%', height: 46, borderRadius: 9, marginTop: 16 }}
          >
            {loading && <Loader2 size={16} className="aurora-spinner" />}
            <span>{loading ? 'Opening workspace...' : 'Continue to workspace'}</span>
          </button>

          <div style={{ marginTop: 14, textAlign: 'center' }}>
            <button
              type="button"
              onClick={onLogout}
              style={{
                border: 'none',
                background: 'transparent',
                color: '#64748B',
                fontSize: '0.84rem',
                fontWeight: 500,
                cursor: 'pointer',
                display: 'inline-flex',
                alignItems: 'center',
                gap: 6,
              }}
            >
              <LogOut size={14} />
              <span>Sign out</span>
            </button>
          </div>
        </>
      )}
    </AuthSplitLayout>
  );
};
