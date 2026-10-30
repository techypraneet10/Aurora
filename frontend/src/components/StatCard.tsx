import React from 'react';
import type { LucideIcon } from 'lucide-react';

interface StatCardProps {
  title: string;
  value: string | number;
  subtitle?: string;
  icon: LucideIcon;
  accentColor?: string;
}

export const StatCard: React.FC<StatCardProps> = ({
  title,
  value,
  subtitle,
  icon: Icon,
  accentColor = 'var(--aurora-cyan)',
}) => {
  return (
    <div className="glass-card stat-card">
      <div className="stat-header">
        <span className="stat-title">{title}</span>
        <div
          className="stat-icon-badge"
          style={{
            borderColor: `rgba(${accentColor === 'var(--aurora-cyan)' ? '0, 242, 254' : '121, 40, 202'}, 0.3)`,
          }}
        >
          <Icon size={18} color={accentColor} />
        </div>
      </div>
      <div className="stat-value" style={{ color: 'var(--text-primary)' }}>
        {value}
      </div>
      {subtitle && <div className="stat-subtitle">{subtitle}</div>}
    </div>
  );
};
