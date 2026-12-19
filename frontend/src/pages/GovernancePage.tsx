import React, { useEffect, useState } from 'react';
import { Shield, Users, Database, Activity, Server, AlertTriangle } from 'lucide-react';
import { apiService } from '../services/api';
import type {
  DatasetPermissionItem,
  MCPStatusResponse,
  SecurityAuditEventItem,
  ServerAccessContext,
  WorkspaceMemberItem,
} from '../types';

interface GovernancePageProps {
  authContext: ServerAccessContext;
}

export const GovernancePage: React.FC<GovernancePageProps> = ({ authContext }) => {
  const [members, setMembers] = useState<WorkspaceMemberItem[]>([]);
  const [permissions, setPermissions] = useState<DatasetPermissionItem[]>([]);
  const [auditEvents, setAuditEvents] = useState<SecurityAuditEventItem[]>([]);
  const [mcpStatus, setMcpStatus] = useState<MCPStatusResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const isAdmin = authContext.role === 'admin' || authContext.permissions.includes('workspace:manage');

  useEffect(() => {
    const load = async () => {
      setError(null);
      try {
        const [dp, mcp] = await Promise.all([
          apiService.getDatasetPermissions(),
          apiService.getMcpStatus(),
        ]);
        setPermissions(dp);
        setMcpStatus(mcp);
        if (isAdmin) {
          const [m, ev] = await Promise.all([
            apiService.getGovernanceMembers(),
            apiService.getSecurityAuditEvents(40),
          ]);
          setMembers(m);
          setAuditEvents(ev);
        }
      } catch (err: any) {
        setError(err?.message || 'Failed to load governance metadata.');
      }
    };
    load();
  }, [authContext.workspace_id, isAdmin]);

  const denials = auditEvents.filter((e) => e.verdict === 'deny');

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      <div className="glass-card" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
          <Shield size={22} color="#2563EB" />
          <div>
            <h2 style={{ margin: 0, fontSize: '1.1rem', fontWeight: 700 }}>
              Workspace Governance &amp; Security Audit
            </h2>
            <p style={{ margin: 0, fontSize: '0.82rem', color: '#64748B' }}>
              Workspace: <strong>{authContext.workspace_name}</strong> ({authContext.workspace_slug}) • Role:{' '}
              <strong style={{ textTransform: 'uppercase' }}>{authContext.role}</strong> • Policy v{authContext.policy_version}
            </p>
          </div>
        </div>
      </div>

      {error && (
        <div className="glass-card" style={{ borderColor: '#FCA5A5', backgroundColor: '#FEF2F2', color: '#B91C1C' }}>
          <AlertTriangle size={16} style={{ marginRight: 8, verticalAlign: 'middle' }} />
          {error}
        </div>
      )}

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: 16 }}>
        <div className="glass-card">
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 12, fontWeight: 700 }}>
            <Server size={18} color="#2563EB" />
            <span>MCP Server Status</span>
          </div>
          {mcpStatus ? (
            <div style={{ fontSize: '0.84rem', display: 'flex', flexDirection: 'column', gap: 6 }}>
              <div>Server: <strong>{mcpStatus.mcp_server}</strong> (v{mcpStatus.mcp_version})</div>
              <div>Transport: <code>{mcpStatus.transport}</code></div>
              <div>Tools: {mcpStatus.tools.map((t) => <code key={t} style={{ marginRight: 6 }}>{t}</code>)}</div>
            </div>
          ) : (
            <div style={{ fontSize: '0.82rem', color: '#64748B' }}>Loading MCP metadata...</div>
          )}
        </div>

        <div className="glass-card">
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 12, fontWeight: 700 }}>
            <Database size={18} color="#2563EB" />
            <span>Dataset Permissions ({permissions.length})</span>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 8, fontSize: '0.82rem' }}>
            {permissions.map((p) => (
              <div key={p.dataset_id} style={{ padding: 8, borderRadius: 8, backgroundColor: '#F8FAFC', border: '1px solid #E2E8F0' }}>
                <div><strong>{p.dataset_id}</strong></div>
                <div style={{ color: '#475569' }}>
                  Query: {p.can_query ? 'Allowed' : 'Denied'} • Export: {p.can_export ? 'Allowed' : 'Denied'}
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {isAdmin && (
        <>
          <div className="glass-card">
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 12, fontWeight: 700 }}>
              <Users size={18} color="#2563EB" />
              <span>Workspace Members ({members.length})</span>
            </div>
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.83rem' }}>
              <thead>
                <tr style={{ textAlign: 'left', borderBottom: '1px solid #E2E8F0', color: '#64748B' }}>
                  <th style={{ padding: '6px 8px' }}>Email</th>
                  <th style={{ padding: '6px 8px' }}>Name</th>
                  <th style={{ padding: '6px 8px' }}>Role</th>
                  <th style={{ padding: '6px 8px' }}>Status</th>
                </tr>
              </thead>
              <tbody>
                {members.map((m) => (
                  <tr key={m.user_id} style={{ borderBottom: '1px solid #F1F5F9' }}>
                    <td style={{ padding: '6px 8px' }}>{m.email}</td>
                    <td style={{ padding: '6px 8px' }}>{m.full_name}</td>
                    <td style={{ padding: '6px 8px', textTransform: 'uppercase', fontWeight: 600 }}>{m.role}</td>
                    <td style={{ padding: '6px 8px' }}>{m.is_active ? 'Active' : 'Inactive'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="glass-card">
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 12 }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontWeight: 700 }}>
                <Activity size={18} color="#2563EB" />
                <span>Security Audit Events ({auditEvents.length})</span>
              </div>
              <span style={{ fontSize: '0.78rem', color: denials.length > 0 ? '#DC2626' : '#16A34A', fontWeight: 700 }}>
                Recent Denials: {denials.length}
              </span>
            </div>
            <div style={{ overflowX: 'auto' }}>
              <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.8rem' }}>
                <thead>
                  <tr style={{ textAlign: 'left', borderBottom: '1px solid #E2E8F0', color: '#64748B' }}>
                    <th style={{ padding: '6px 8px' }}>Action</th>
                    <th style={{ padding: '6px 8px' }}>Resource</th>
                    <th style={{ padding: '6px 8px' }}>Verdict</th>
                    <th style={{ padding: '6px 8px' }}>Reason</th>
                    <th style={{ padding: '6px 8px' }}>Principal</th>
                  </tr>
                </thead>
                <tbody>
                  {auditEvents.map((ev) => (
                    <tr key={ev.event_id} style={{ borderBottom: '1px solid #F1F5F9' }}>
                      <td style={{ padding: '6px 8px' }}><code>{ev.action}</code></td>
                      <td style={{ padding: '6px 8px' }}>{ev.resource_type} {ev.resource_id ? `(${ev.resource_id})` : ''}</td>
                      <td style={{ padding: '6px 8px', fontWeight: 700, color: ev.verdict === 'deny' ? '#DC2626' : '#16A34A' }}>
                        {ev.verdict.toUpperCase()}
                      </td>
                      <td style={{ padding: '6px 8px', color: '#64748B' }}>{ev.denial_reason || '-'}</td>
                      <td style={{ padding: '6px 8px' }}><code>{ev.principal_id || '-'}</code></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  );
};
