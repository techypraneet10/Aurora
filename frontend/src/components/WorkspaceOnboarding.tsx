import React, { useState } from 'react';
import { AlertCircle, Building2, KeyRound, Loader2, LogOut, Sparkles } from 'lucide-react';
import { apiService } from '../services/api';
import { AuthSplitLayout } from './AuthSplitLayout';
import type { OnboardingStatusResponse, ServerAccessContext } from '../types';

interface WorkspaceOnboardingProps {
  status: OnboardingStatusResponse;
  onComplete: (ctx: ServerAccessContext) => void;
  onLogout: () => Promise<void>;
}

export const WorkspaceOnboarding: React.FC<WorkspaceOnboardingProps> = ({
  status,
  onComplete,
  onLogout,
}) => {
  const [workspaceName, setWorkspaceName] = useState('');
  const [workspaceSlug, setWorkspaceSlug] = useState('');
  const [inviteToken, setInviteToken] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleCreateWorkspace = async (e: React.FormEvent) => {
    e.preventDefault();
    if (loading) return;
    if (!workspaceName.trim()) {
      setError('Please enter a workspace name.');
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const res = await apiService.createOnboardingWorkspace(
        workspaceName.trim(),
        workspaceSlug.trim() || undefined
      );
      onComplete(res.context);
    } catch (err: any) {
      setError(String(err?.message || 'Unable to create workspace.'));
    } finally {
      setLoading(false);
    }
  };

  const handleAcceptInvite = async (e: React.FormEvent) => {
    e.preventDefault();
    if (loading) return;
    if (!inviteToken.trim()) {
      setError('Please enter your workspace invitation token.');
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const res = await apiService.acceptOnboardingInvite(inviteToken.trim());
      onComplete(res.context);
    } catch (err: any) {
      setError(String(err?.message || 'Unable to accept invitation.'));
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthSplitLayout
      heading="Workspace Onboarding"
      subtitle={`Signed in as ${status.user.full_name} (${status.user.email})`}
      ariaLabel="Workspace onboarding"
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

      {status.allow_self_service_workspace ? (
        <form onSubmit={handleCreateWorkspace} style={{ display: 'flex', flexDirection: 'column', gap: 14, marginBottom: 18 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, color: '#1E3A8A', fontWeight: 600, fontSize: '0.9rem' }}>
            <Building2 size={16} />
            <span>Create your workspace</span>
          </div>
          <div>
            <label htmlFor="onboarding-ws-name" style={{ display: 'block', fontSize: '0.84rem', fontWeight: 500, color: '#334155', marginBottom: 6 }}>
              Workspace name
            </label>
            <input
              id="onboarding-ws-name"
              type="text"
              value={workspaceName}
              onChange={(e) => setWorkspaceName(e.target.value)}
              placeholder="e.g. Acme Analytics"
              className="aurora-input"
            />
          </div>
          <div>
            <label htmlFor="onboarding-ws-slug" style={{ display: 'block', fontSize: '0.84rem', fontWeight: 500, color: '#334155', marginBottom: 6 }}>
              Workspace slug (optional)
            </label>
            <input
              id="onboarding-ws-slug"
              type="text"
              value={workspaceSlug}
              onChange={(e) => setWorkspaceSlug(e.target.value)}
              placeholder="e.g. acme-analytics"
              className="aurora-input"
            />
          </div>
          <button type="submit" disabled={loading} className="aurora-btn-primary" style={{ width: '100%', height: 46, borderRadius: 9 }}>
            {loading && <Loader2 size={16} className="aurora-spinner" />}
            <span>Create &amp; Enter Workspace</span>
          </button>
        </form>
      ) : (
        <div
          style={{
            display: 'flex',
            alignItems: 'flex-start',
            gap: 10,
            padding: '11px 13px',
            backgroundColor: '#EFF6FF',
            border: '1px solid #BFDBFE',
            borderRadius: 9,
            color: '#1E40AF',
            fontSize: '0.83rem',
            marginBottom: 16,
            lineHeight: 1.45,
          }}
        >
          <Sparkles size={16} style={{ flexShrink: 0, marginTop: 2 }} />
          <span>
            Your account is authenticated, but you are not yet assigned to a workspace. Enter an administrator invitation token below to join.
          </span>
        </div>
      )}

      <form
        onSubmit={handleAcceptInvite}
        style={{
          display: 'flex',
          flexDirection: 'column',
          gap: 12,
          paddingTop: status.allow_self_service_workspace ? 16 : 0,
          borderTop: status.allow_self_service_workspace ? '1px solid #E2E8F0' : 'none',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, color: '#1E3A8A', fontWeight: 600, fontSize: '0.9rem' }}>
          <KeyRound size={16} />
          <span>Join with an invitation token</span>
        </div>
        <div>
          <label htmlFor="onboarding-invite-token" style={{ display: 'block', fontSize: '0.84rem', fontWeight: 500, color: '#334155', marginBottom: 6 }}>
            Invitation token
          </label>
          <input
            id="onboarding-invite-token"
            type="text"
            value={inviteToken}
            onChange={(e) => setInviteToken(e.target.value)}
            placeholder="Paste your workspace invitation token"
            className="aurora-input"
          />
        </div>
        <button
          type="submit"
          disabled={loading}
          className="aurora-gateway-btn aurora-gateway-outline"
        >
          Accept Invitation
        </button>
      </form>

      <div style={{ marginTop: 14, textAlign: 'center' }}>
        <button
          type="button"
          onClick={() => void onLogout()}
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
    </AuthSplitLayout>
  );
};
