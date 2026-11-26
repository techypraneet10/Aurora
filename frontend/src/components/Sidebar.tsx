import React from 'react';
import {
  LayoutDashboard,
  BrainCircuit,
  BarChart3,
  Table,
  Cpu,
  Sliders,
  Sparkles,
} from 'lucide-react';

export type NavTab = 'dashboard' | 'ask-data' | 'agents' | 'analytics' | 'dataset' | 'settings';

interface SidebarProps {
  currentTab: NavTab;
  onSelectTab: (tab: NavTab) => void;
}

export const Sidebar: React.FC<SidebarProps> = ({ currentTab, onSelectTab }) => {
  const navItems = [
    { id: 'dashboard' as NavTab, label: 'Executive Command', icon: LayoutDashboard },
    { id: 'ask-data' as NavTab, label: 'Ask Data', icon: Sparkles },
    { id: 'agents' as NavTab, label: 'Autonomous Research', icon: BrainCircuit },
    { id: 'analytics' as NavTab, label: 'Statistical Intelligence', icon: BarChart3 },
    { id: 'dataset' as NavTab, label: 'Olist Dataset Explorer', icon: Table },
    { id: 'settings' as NavTab, label: 'System & Diagnostics', icon: Sliders },
  ];

  return (
    <aside className="app-sidebar">
      {/* Brand Section */}
      <div className="brand-section">
        <div className="brand-logo-icon">
          <Cpu size={18} color="#FFFFFF" />
        </div>
        <div>
          <div className="brand-title gradient-text">AURORA</div>
          <div className="brand-subtitle">AI Data Analyst</div>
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
              <Icon
                size={16}
                color={isActive ? '#2563EB' : '#64748B'}
              />
              <span>{item.label}</span>
            </button>
          );
        })}
      </nav>

      {/* Compact Minimal Footer */}
      <div className="sidebar-footer">
        <div
          style={{
            padding: '8px 10px',
            borderRadius: 'var(--radius-sm)',
            background: '#F8FAFC',
            border: '1px solid #E2E8F0',
            fontSize: '0.72rem',
            color: '#64748B',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
          }}
        >
          <span>AURORA Core</span>
          <span style={{ color: '#2563EB', fontWeight: 600 }}>v0.1.0</span>
        </div>
      </div>
    </aside>
  );
};
