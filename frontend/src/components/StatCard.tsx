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
  accentColor = '#2563EB',
}) => {
  return (
    <div className="glass-card stat-card">
      <div className="stat-header">
        <span className="stat-title">{title}</span>
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            width: '34px',
            height: '34px',
            borderRadius: '8px',
            backgroundColor: '#EFF6FF',
            border: '1px solid #DBEAFE',
          }}
        >
          <Icon size={18} color={accentColor} />
        </div>
      </div>
      <div className="stat-value" style={{ color: '#0F172A' }}>
        {value}
      </div>
      {subtitle && <div className="stat-subtitle">{subtitle}</div>}
    </div>
  );
};
