import React from 'react';
import { AuroraLogo } from './AuroraLogo';

interface AuthSplitLayoutProps {
  heading: string;
  subtitle: string;
  ariaLabel: string;
  children: React.ReactNode;
}

export const AuthSplitLayout: React.FC<AuthSplitLayoutProps> = ({
  heading,
  subtitle,
  ariaLabel,
  children,
}) => {
  return (
    <main className="aurora-auth-shell">
      {/* Left Branding Panel (46% desktop, hidden on tablet/mobile) */}
      <section className="aurora-auth-brand-col" aria-label="AURORA product overview">
        <div className="aurora-auth-brand-panel">
          <div style={{ position: 'relative', zIndex: 2 }}>
            <AuroraLogo variant="white" size="md" />
          </div>

          <div
            className="aurora-auth-brand-hero"
            style={{ position: 'relative', zIndex: 2, maxWidth: 420, margin: 'auto 0' }}
          >
            <h1
              style={{
                fontSize: 'clamp(2rem, 3.2vw, 2.85rem)',
                fontWeight: 700,
                lineHeight: 1.12,
                letterSpacing: '-0.025em',
                color: '#FFFFFF',
                marginBottom: 16,
              }}
            >
              Your data.
              <br />
              <span style={{ color: '#93C5FD' }}>Understood by AI.</span>
            </h1>
            <p
              style={{
                fontSize: 'clamp(0.95rem, 1.1vw, 1.04rem)',
                lineHeight: 1.6,
                color: 'rgba(255, 255, 255, 0.88)',
                maxWidth: 380,
                margin: 0,
              }}
            >
              Transform complex business data into actionable, evidence-backed intelligence.
            </p>
          </div>

          <div
            style={{
              position: 'relative',
              zIndex: 2,
              fontSize: '0.86rem',
              fontWeight: 500,
              color: 'rgba(255, 255, 255, 0.84)',
              letterSpacing: '0.01em',
            }}
          >
            Secure. Intelligent. Explainable.
          </div>

          <svg
            aria-hidden="true"
            viewBox="0 0 500 500"
            style={{
              position: 'absolute',
              right: -70,
              bottom: -70,
              width: 420,
              height: 420,
              pointerEvents: 'none',
              zIndex: 1,
              opacity: 0.22,
            }}
          >
            <circle cx="420" cy="420" r="140" fill="none" stroke="#FFFFFF" strokeWidth="1.5" />
            <circle cx="420" cy="420" r="210" fill="none" stroke="#FFFFFF" strokeWidth="1.5" />
            <circle cx="420" cy="420" r="280" fill="none" stroke="#FFFFFF" strokeWidth="1.5" />
            <circle cx="420" cy="420" r="350" fill="none" stroke="#FFFFFF" strokeWidth="1.2" />
            <circle cx="420" cy="420" r="420" fill="none" stroke="#FFFFFF" strokeWidth="1" />
          </svg>
        </div>
      </section>

      {/* Right Authentication Panel (54% desktop, 100% tablet/mobile) */}
      <section className="aurora-auth-form-col" aria-label={ariaLabel}>
        <div className="aurora-auth-form-card">
          <div style={{ textAlign: 'center', marginBottom: 20 }}>
            <div style={{ display: 'inline-flex', justifyContent: 'center', marginBottom: 14 }}>
              <AuroraLogo variant="blue" size="lg" />
            </div>
            <h2
              style={{
                fontSize: 'clamp(1.75rem, 2.2vw, 2rem)',
                fontWeight: 700,
                color: '#101828',
                letterSpacing: '-0.02em',
                lineHeight: 1.2,
                margin: '0 0 6px 0',
              }}
            >
              {heading}
            </h2>
            <p style={{ fontSize: '0.94rem', color: '#64748B', margin: 0, lineHeight: 1.5 }}>
              {subtitle}
            </p>
          </div>

          {children}

          <footer style={{ marginTop: 20, textAlign: 'center', color: '#64748B' }}>
            <p style={{ fontSize: '0.78rem', margin: '0 0 4px 0' }}>Protected by secure authentication.</p>
            <p style={{ fontSize: '0.74rem', color: '#94A3B8', margin: 0 }}>
              &copy; {new Date().getFullYear()} AURORA
            </p>
          </footer>
        </div>
      </section>
    </main>
  );
};
