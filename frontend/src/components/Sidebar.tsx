import React from 'react';
import {
  LayoutDashboard,
  BrainCircuit,
  BarChart3,
  Table,
  Cpu,
  Sliders,
} from 'lucide-react';

export type NavTab = 'dashboard' | 'agents' | 'analytics' | 'dataset' | 'settings';

interface SidebarProps {
  currentTab: NavTab;
  onSelectTab: (tab: NavTab) => void;
}

export const Sidebar: React.FC<SidebarProps> = ({ currentTab, onSelectTab }) => {
  const navItems = [
    { id: 'dashboard' as NavTab, label: 'Executive Command', icon: LayoutDashboard },
    { id: 'agents' as NavTab, label: 'Autonomous Research', icon: BrainCircuit, badge: 'LangGraph' },
    { id: 'analytics' as NavTab, label: 'Statistical Intelligence', icon: BarChart3 },
    { id: 'dataset' as NavTab, label: 'Olist Dataset Explorer', icon: Table },
    { id: 'settings' as NavTab, label: 'System & Diagnostics', icon: Sliders },
  ];

  return (
    <aside className="app-sidebar">
      {/* Brand Section */}
      <div className="brand-section">
        <div className="brand-logo-icon">
          <Cpu size={22} color="#050813" />
        </div>
        <div>
          <div className="brand-title gradient-text">AURORA</div>
          <div className="brand-subtitle">Autonomous BI Engine</div>
        </div>
      </div>

      {/* Navigation Menu */}
      <nav className="nav-menu">
        {navItems.map((item) => {
          const Icon = item.icon;
          const isActive = currentTab === item.id;
          return (
            <button
              key={item.id}
              className={`nav-item ${isActive ? 'active' : ''}`}
              onClick={() => onSelectTab(item.id)}
            >
              <Icon size={18} color={isActive ? 'var(--aurora-cyan)' : 'inherit'} />
              <span>{item.label}</span>
              {item.badge && (
                <span
                  style={{
                    marginLeft: 'auto',
                    fontSize: '0.68rem',
                    padding: '2px 6px',
                    borderRadius: '4px',
                    background: 'rgba(121, 40, 202, 0.3)',
                    color: '#c084fc',
                    fontWeight: 600,
                  }}
                >
                  {item.badge}
                </span>
              )}
            </button>
          );
        })}
      </nav>

      {/* Sidebar Footer */}
      <div className="sidebar-footer">
        <div
          style={{
            padding: '12px',
            borderRadius: 'var(--radius-md)',
            background: 'rgba(255, 255, 255, 0.02)',
            border: '1px solid var(--border-subtle)',
            fontSize: '0.74rem',
            color: 'var(--text-muted)',
            lineHeight: 1.5,
          }}
        >
          <div style={{ fontWeight: 600, color: 'var(--text-primary)', marginBottom: 2 }}>
            AURORA Core v0.1.0
          </div>
          <div>Python 3.11 • FastAPI • LangGraph</div>
        </div>
      </div>
    </aside>
  );
};
