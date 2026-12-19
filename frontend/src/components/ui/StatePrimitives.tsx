import React from 'react';
import { AlertCircle, RefreshCw, Inbox } from 'lucide-react';

export const AuroraBadge: React.FC<{
  tone?: 'blue' | 'success' | 'warning' | 'error' | 'neutral';
  children: React.ReactNode;
}> = ({ tone = 'neutral', children }) => {
  const styles: Record<string, React.CSSProperties> = {
    blue: { backgroundColor: '#EFF6FF', color: '#1D4ED8', border: '1px solid #BFDBFE' },
    success: { backgroundColor: '#F0FDF4', color: '#15803D', border: '1px solid #BBF7D0' },
    warning: { backgroundColor: '#FFFBEB', color: '#B45309', border: '1px solid #FDE68A' },
    error: { backgroundColor: '#FEF2F2', color: '#B91C1C', border: '1px solid #FECACA' },
    neutral: { backgroundColor: '#F8FAFC', color: '#475569', border: '1px solid #E2E8F0' },
  };
  return (
    <span
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        gap: 6,
        padding: '3px 10px',
        borderRadius: 9999,
        fontSize: '0.75rem',
        fontWeight: 600,
        lineHeight: 1.4,
        ...styles[tone],
      }}
    >
      {children}
    </span>
  );
};

export const SkeletonBlock: React.FC<{ height?: number; width?: string; radius?: number }> = ({
  height = 18,
  width = '100%',
  radius = 8,
}) => (
  <div
    className="aurora-skeleton"
    style={{ height, width, borderRadius: radius }}
    aria-hidden="true"
  />
);

export const EmptyState: React.FC<{
  title: string;
  description: string;
  action?: React.ReactNode;
}> = ({ title, description, action }) => (
  <div
    style={{
      padding: '36px 24px',
      textAlign: 'center',
      backgroundColor: '#FFFFFF',
      border: '1px solid #E2E8F0',
      borderRadius: 12,
    }}
  >
    <div
      style={{
        width: 40,
        height: 40,
        margin: '0 auto 12px',
        borderRadius: 10,
        backgroundColor: '#EFF6FF',
        color: '#2563EB',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
      }}
    >
      <Inbox size={20} />
    </div>
    <h3 style={{ fontSize: '0.98rem', fontWeight: 600, color: '#101828', marginBottom: 6 }}>{title}</h3>
    <p style={{ fontSize: '0.86rem', color: '#64748B', maxWidth: 420, margin: '0 auto' }}>{description}</p>
    {action && <div style={{ marginTop: 16 }}>{action}</div>}
  </div>
);

export const ErrorState: React.FC<{
  title?: string;
  message: string;
  onRetry?: () => void;
}> = ({ title = 'Unable to load data', message, onRetry }) => (
  <div
    role="alert"
    style={{
      padding: '16px 18px',
      backgroundColor: '#FEF2F2',
      border: '1px solid #FECACA',
      borderRadius: 10,
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'space-between',
      gap: 12,
      color: '#B91C1C',
    }}
  >
    <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
      <AlertCircle size={18} style={{ flexShrink: 0 }} />
      <div>
        <div style={{ fontSize: '0.86rem', fontWeight: 600 }}>{title}</div>
        <div style={{ fontSize: '0.82rem', color: '#991B1B' }}>{message}</div>
      </div>
    </div>
    {onRetry && (
      <button
        type="button"
        onClick={onRetry}
        className="aurora-btn-secondary"
        style={{ padding: '6px 12px', fontSize: '0.8rem' }}
      >
        <RefreshCw size={14} />
        <span>Retry</span>
      </button>
    )}
  </div>
);
