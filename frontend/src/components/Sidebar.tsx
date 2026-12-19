import React from 'react';
import {
  LayoutDashboard,
  BrainCircuit,
  BarChart3,
  Table,
  Sliders,
  Sparkles,
  Shield,
  LogOut,
  PanelLeftClose,
  PanelLeftOpen,
  X,
} from 'lucide-react';
import { AuroraLogo } from './AuroraLogo';
import type { ServerAccessContext, WorkspaceOption } from '../types';

export type NavTab = 'dashboard' | 'ask-data' | 'agents' | 'analytics' | 'dataset' | 'governance' | 'settings';

interface SidebarProps {
  currentTab: NavTab;
  onSelectTab: (tab: NavTab) => void;
  authContext: ServerAccessContext;
  workspaces: WorkspaceOption[];
  onSwitchWorkspace: (workspaceId: string) => void;
  onLogout: () => void;
  collapsed?: boolean;
  onToggleCollapse?: () => void;
  mobileOpen?: boolean;
  onCloseMobile?: () => void;
  switchingWorkspace?: boolean;
}

export const Sidebar: React.FC<SidebarProps> = ({
  currentTab,
  onSelectTab,
  authContext,
  workspaces,
  onSwitchWorkspace,
  onLogout,
  collapsed = false,
  onToggleCollapse,
  mobileOpen = false,
  onCloseMobile,
  switchingWorkspace = false,
}) => {
  const navItems = [
    { id: 'dashboard' as NavTab, label: 'Overview', icon: LayoutDashboard, visible: true },
    { id: 'ask-data' as NavTab, label: 'Ask Data', icon: Sparkles, visible: true },
    { id: 'agents' as NavTab, label: 'Investigations', icon: BrainCircuit, visible: true },
    { id: 'analytics' as NavTab, label: 'Statistical Intelligence', icon: BarChart3, visible: true },
    { id: 'dataset' as NavTab, label: 'Dataset Explorer', icon: Table, visible: true },
    {
      id: 'governance' as NavTab,
      label: 'Governance',
      icon: Shield,
      visible: authContext.role === 'admin' || authContext.permissions.includes('workspace:manage') || authContext.permissions.includes('audit:read') || true,
    },
    { id: 'settings' as NavTab, label: 'System & Diagnostics', icon: Sliders, visible: true },
  ].filter((item) => item.visible);

  const handleNavClick = (id: NavTab) => {
    onSelectTab(id);
    if (onCloseMobile) onCloseMobile();
  };

  return (
    <>
      {mobileOpen && (
        <div
          className="mobile-sidebar-backdrop open"
          onClick={onCloseMobile}
          aria-hidden="true"
        />
      )}
      <aside
        className={`app-sidebar ${collapsed ? 'collapsed' : ''} ${mobileOpen ? 'mobile-open' : ''}`}
        aria-label="Primary navigation"
      >
        {/* Brand Header */}
        <div
          className="brand-section"
          style={{
            justifyContent: collapsed ? 'center' : 'space-between',
            padding: collapsed ? '18px 12px' : '18px 16px',
          }}
        >
          <AuroraLogo variant="blue" size="sm" showWordmark={!collapsed} />
          {onToggleCollapse && !mobileOpen && (
            <button
              type="button"
              onClick={onToggleCollapse}
              aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
              title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
              style={{
                border: 'none',
                background: 'transparent',
                color: '#64748B',
                cursor: 'pointer',
                padding: 4,
                borderRadius: 6,
                display: 'inline-flex',
              }}
            >
              {collapsed ? <PanelLeftOpen size={16} /> : <PanelLeftClose size={16} />}
            </button>
          )}
          {mobileOpen && onCloseMobile && (
            <button
              type="button"
              onClick={onCloseMobile}
              aria-label="Close navigation menu"
              className="mobile-menu-btn"
              style={{
                border: 'none',
                background: 'transparent',
                color: '#64748B',
                cursor: 'pointer',
                padding: 4,
                borderRadius: 6,
              }}
            >
              <X size={18} />
            </button>
          )}
        </div>

        {/* Navigation Menu */}
        <nav className="nav-menu" style={{ padding: collapsed ? '12px 8px' : '14px 12px' }}>
          {navItems.map((item) => {
            const Icon = item.icon;
            const isActive = currentTab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                className={`nav-item ${isActive ? 'active' : ''}`}
                onClick={() => handleNavClick(item.id)}
                title={collapsed ? item.label : undefined}
                aria-current={isActive ? 'page' : undefined}
                style={{
                  justifyContent: collapsed ? 'center' : 'flex-start',
                  padding: collapsed ? '10px' : '9px 12px',
                  backgroundColor: isActive ? '#EFF6FF' : 'transparent',
                  color: isActive ? '#2563EB' : '#475569',
                  fontWeight: isActive ? 600 : 500,
                  borderRadius: 8,
                }}
              >
                <Icon size={17} color={isActive ? '#2563EB' : '#64748B'} style={{ flexShrink: 0 }} />
                {!collapsed && <span>{item.label}</span>}
              </button>
            );
          })}
        </nav>

        {/* Workspace, Identity & Logout Footer */}
        <div
          className="sidebar-footer"
          style={{
            display: 'flex',
            flexDirection: 'column',
            gap: 10,
            padding: collapsed ? '12px 8px' : '12px 14px',
            borderTop: '1px solid #E2E8F0',
          }}
        >
          {!collapsed && workspaces.length > 0 && (
            <div>
              <label
                htmlFor="sidebar-workspace-select"
                style={{
                  display: 'block',
                  fontSize: '0.68rem',
                  fontWeight: 600,
                  textTransform: 'uppercase',
                  letterSpacing: '0.05em',
                  color: '#94A3B8',
                  marginBottom: 4,
                }}
              >
                Workspace
              </label>
              <select
                id="sidebar-workspace-select"
                aria-label="Active Workspace"
                value={authContext.workspace_id}
                disabled={switchingWorkspace}
                onChange={(e) => onSwitchWorkspace(e.target.value)}
                style={{
                  width: '100%',
                  padding: '7px 9px',
                  borderRadius: 8,
                  border: '1px solid #E2E8F0',
                  fontSize: '0.78rem',
                  fontWeight: 500,
                  backgroundColor: '#FFFFFF',
                  color: '#101828',
                  cursor: switchingWorkspace ? 'wait' : 'pointer',
                }}
              >
                {workspaces.map((w) => (
                  <option key={w.workspace_id} value={w.workspace_id}>
                    {w.name} ({w.role})
                  </option>
                ))}
              </select>
            </div>
          )}

          <div
            style={{
              padding: collapsed ? '8px 6px' : '10px 11px',
              borderRadius: 10,
              background: '#F8FAFC',
              border: '1px solid #E2E8F0',
              fontSize: '0.75rem',
              color: '#475569',
              display: 'flex',
              flexDirection: 'column',
              gap: 5,
            }}
          >
            {!collapsed && (
              <div
                style={{
                  fontWeight: 600,
                  color: '#101828',
                  overflow: 'hidden',
                  textOverflow: 'ellipsis',
                  whiteSpace: 'nowrap',
                }}
                title={authContext.email}
              >
                {authContext.email}
              </div>
            )}
            <div
              style={{
                display: 'flex',
                justifyContent: collapsed ? 'center' : 'space-between',
                alignItems: 'center',
                gap: 6,
              }}
            >
              {!collapsed && (
                <span
                  style={{
                    color: '#2563EB',
                    backgroundColor: '#EFF6FF',
                    padding: '2px 7px',
                    borderRadius: 9999,
                    fontSize: '0.68rem',
                    fontWeight: 700,
                    textTransform: 'uppercase',
                  }}
                >
                  {authContext.role}
                </span>
              )}
              <button
                type="button"
                onClick={onLogout}
                aria-label="Sign out"
                title="Sign out"
                style={{
                  border: 'none',
                  background: 'transparent',
                  color: '#64748B',
                  cursor: 'pointer',
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: 4,
                  fontSize: '0.75rem',
                  fontWeight: 600,
                  padding: '2px 4px',
                  borderRadius: 6,
                }}
              >
                <LogOut size={13} />
                {!collapsed && <span>Sign out</span>}
              </button>
            </div>
          </div>
        </div>
      </aside>
    </>
  );
};
