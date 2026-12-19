import React, { useEffect, useMemo, useState } from 'react';
import {
  AlertCircle,
  ArrowLeft,
  CheckCircle2,
  Eye,
  EyeOff,
  Info,
  Loader2,
  MailCheck,
  ShieldCheck,
} from 'lucide-react';
import { apiService } from '../services/api';
import { AuthSplitLayout } from './AuthSplitLayout';
import type { AuthCapabilities, ServerAccessContext } from '../types';

type AuthView =
  | 'gateway'
  | 'login'
  | 'register'
  | 'verify-email'
  | 'forgot-password'
  | 'reset-password';

interface LoginScreenProps {
  onSuccess: (ctx: ServerAccessContext, hadExplicitWorkspaceSlug: boolean) => void;
  onOnboardingRequired: () => void;
  sessionExpired?: boolean;
}

const DEFAULT_CAPABILITIES: AuthCapabilities = {
  google_enabled: false,
  apple_enabled: false,
  public_registration_enabled: false,
  self_service_workspace_enabled: false,
  smtp_configured: false,
};

function getInitialViewAndToken(): { view: AuthView; token: string } {
  if (typeof window === 'undefined') return { view: 'gateway', token: '' };
  const params = new URLSearchParams(window.location.search);
  const v = params.get('auth_view');
  const tok = params.get('token') || '';
  if (v === 'verify-email') return { view: 'verify-email', token: tok };
  if (v === 'reset-password') return { view: 'reset-password', token: tok };
  if (v === 'login') return { view: 'login', token: '' };
  if (v === 'register') return { view: 'register', token: '' };
  return { view: 'gateway', token: '' };
}

function evaluatePasswordStrength(pw: string): { label: string; score: number; color: string } {
  let score = 0;
  if (pw.length >= 8) score += 1;
  if (/[A-Z]/.test(pw) && /[a-z]/.test(pw)) score += 1;
  if (/\d/.test(pw)) score += 1;
  if (/[^A-Za-z0-9]/.test(pw)) score += 1;
  if (score <= 1) return { label: 'Weak (8+ chars, mixed case & digit)', score, color: '#DC2626' };
  if (score === 2) return { label: 'Fair (add digits or symbols)', score, color: '#D97706' };
  if (score === 3) return { label: 'Good', score, color: '#2563EB' };
  return { label: 'Strong', score, color: '#16A34A' };
}

const VIEW_HEADERS: Record<AuthView, { heading: string; subtitle: string }> = {
  gateway: {
    heading: 'Welcome to AURORA',
    subtitle: 'Your intelligent analytics workspace awaits.',
  },
  login: {
    heading: 'Welcome back',
    subtitle: 'Sign in to your intelligent workspace.',
  },
  register: {
    heading: 'Create your account',
    subtitle: 'Register for governed access to AURORA.',
  },
  'verify-email': {
    heading: 'Verify your email',
    subtitle: 'Confirm your email address to activate sign-in.',
  },
  'forgot-password': {
    heading: 'Forgot password',
    subtitle: 'Request a secure, single-use password reset link.',
  },
  'reset-password': {
    heading: 'Set a new password',
    subtitle: 'Active sessions will be revoked upon password reset.',
  },
};

const AppleIcon: React.FC = () => (
  <svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
    <path d="M17.05 20.28c-.98.95-2.05.8-3.08.35-1.09-.46-2.09-.48-3.24 0-1.44.62-2.2.44-3.06-.35C2.79 15.25 3.51 7.59 9.05 7.31c1.35.07 2.29.74 3.08.8 1.18-.24 2.31-.93 3.57-.84 1.51.12 2.65.72 3.4 1.8-3.12 1.87-2.38 5.98.48 7.13-.57 1.5-1.31 2.99-2.54 4.08ZM12.03 7.25c-.15-2.23 1.66-4.07 3.74-4.25.29 2.58-2.34 4.5-3.74 4.25Z" />
  </svg>
);

const GoogleIcon: React.FC = () => (
  <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true">
    <path
      fill="#4285F4"
      d="M23.745 12.27c0-.79-.07-1.54-.19-2.27H12v4.51h6.6c-.29 1.52-1.14 2.82-2.4 3.68v3.05h3.88c2.27-2.09 3.665-5.17 3.665-8.97Z"
    />
    <path
      fill="#34A853"
      d="M12 24c3.24 0 5.95-1.08 7.93-2.91l-3.88-3.05c-1.08.72-2.45 1.16-4.05 1.16-3.12 0-5.77-2.11-6.72-4.96H1.29v3.14C3.26 21.3 7.31 24 12 24Z"
    />
    <path
      fill="#FBBC05"
      d="M5.28 14.24c-.24-.72-.38-1.49-.38-2.24s.14-1.52.38-2.24V6.62H1.29C.47 8.24 0 10.06 0 12s.47 3.76 1.29 5.38l3.99-3.14Z"
    />
    <path
      fill="#EA4335"
      d="M12 4.75c1.77 0 3.35.61 4.6 1.8l3.42-3.42C17.95 1.19 15.24 0 12 0 7.31 0 3.26 2.7 1.29 6.62l3.99 3.14c.95-2.85 3.6-4.96 6.72-4.96Z"
    />
  </svg>
);

export const LoginScreen: React.FC<LoginScreenProps> = ({
  onSuccess,
  onOnboardingRequired,
  sessionExpired = false,
}) => {
  const initial = useMemo(() => getInitialViewAndToken(), []);
  const [view, setView] = useState<AuthView>(initial.view);
  const [capabilities, setCapabilities] = useState<AuthCapabilities>(DEFAULT_CAPABILITIES);

  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [workspaceSlug, setWorkspaceSlug] = useState('');
  const [actionToken, setActionToken] = useState(initial.token);
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [showPolicyModal, setShowPolicyModal] = useState<'terms' | 'privacy' | null>(null);

  useEffect(() => {
    let active = true;
    apiService
      .getAuthCapabilities()
      .then((caps) => {
        if (active) setCapabilities(caps);
      })
      .catch(() => {
        // Keep safe closed defaults
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (initial.view === 'verify-email' && initial.token) {
      setLoading(true);
      apiService
        .verifyEmail(initial.token)
        .then((res) => {
          setNotice(res.message);
          setError(null);
        })
        .catch((err: any) => {
          setError(String(err?.message || 'Verification failed.'));
        })
        .finally(() => setLoading(false));
    }
  }, [initial.view, initial.token]);

  const switchView = (next: AuthView) => {
    setError(null);
    setNotice(null);
    setView(next);
  };

  const handleOAuthStart = (provider: 'apple' | 'google') => {
    setError(null);
    setNotice(null);
    if (provider === 'apple') {
      if (!capabilities.apple_enabled) {
        setNotice(
          'Sign in with Apple is not configured on this server. Configure APPLE_* OAuth credentials or sign in with email.'
        );
        return;
      }
      window.location.href = apiService.getAppleOAuthStartUrl();
      return;
    }
    if (!capabilities.google_enabled) {
      setNotice(
        'Continue with Google is not configured on this server. Configure GOOGLE_* OAuth credentials or sign in with email.'
      );
      return;
    }
    window.location.href = apiService.getGoogleOAuthStartUrl();
  };

  const handleLoginSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (loading) return;

    const trimmedEmail = email.trim();
    const trimmedSlug = workspaceSlug.trim();
    if (!trimmedEmail || !password) {
      setError('Please enter both your email address and password.');
      return;
    }

    setLoading(true);
    setError(null);
    setNotice(null);
    try {
      const res = await apiService.login(trimmedEmail, password, trimmedSlug || undefined);
      if (res.onboarding_required) {
        onOnboardingRequired();
        return;
      }
      if (res.context) {
        onSuccess(res.context, Boolean(trimmedSlug));
      }
    } catch (err: any) {
      const raw = String(err?.message || '');
      if (raw.includes('429') || raw.toLowerCase().includes('rate')) {
        setError('Too many sign-in attempts. Please wait a moment and try again.');
      } else if (raw.toLowerCase().includes('verification')) {
        setError('Email verification is required before signing in.');
      } else if (raw.toLowerCase().includes('network') || raw.toLowerCase().includes('fetch')) {
        setError('Unable to reach the authentication service. Please check your connection.');
      } else if (raw.toLowerCase().includes('workspace') || raw.toLowerCase().includes('membership')) {
        setError('Invalid credentials or unauthorized workspace access.');
      } else {
        setError('Invalid email address or password. Please try again.');
      }
    } finally {
      setLoading(false);
    }
  };

  const handleRegisterSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (loading || !capabilities.public_registration_enabled) return;
    if (!fullName.trim() || !email.trim() || !password) {
      setError('Please complete all required registration fields.');
      return;
    }
    if (password.length < 8) {
      setError('Password must be at least 8 characters long.');
      return;
    }
    if (password !== confirmPassword) {
      setError('Passwords do not match.');
      return;
    }

    setLoading(true);
    setError(null);
    setNotice(null);
    try {
      const res = await apiService.registerAccount(fullName.trim(), email.trim(), password);
      setPassword('');
      setConfirmPassword('');
      setView('verify-email');
      setNotice(
        res.email_delivered
          ? res.message
          : `${res.message} (Note: SMTP email delivery is not configured on this server; contact an administrator for verification.)`
      );
    } catch (err: any) {
      setError(String(err?.message || 'Registration could not be completed.'));
    } finally {
      setLoading(false);
    }
  };

  const handleVerifyEmailSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (loading) return;
    if (!actionToken.trim()) {
      setError('Please enter your verification token.');
      return;
    }
    setLoading(true);
    setError(null);
    setNotice(null);
    try {
      const res = await apiService.verifyEmail(actionToken.trim());
      setNotice(res.message);
    } catch (err: any) {
      setError(String(err?.message || 'Verification failed.'));
    } finally {
      setLoading(false);
    }
  };

  const handleResendVerification = async () => {
    if (loading || !email.trim()) {
      if (!email.trim()) setError('Enter your email address first to resend verification.');
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const res = await apiService.resendVerification(email.trim());
      setNotice(res.message);
    } catch (err: any) {
      setError(String(err?.message || 'Unable to resend verification email.'));
    } finally {
      setLoading(false);
    }
  };

  const handleForgotSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (loading) return;
    if (!email.trim()) {
      setError('Please enter your email address.');
      return;
    }
    setLoading(true);
    setError(null);
    setNotice(null);
    try {
      const res = await apiService.forgotPassword(email.trim());
      setNotice(res.message);
    } catch (err: any) {
      setError(String(err?.message || 'Unable to process password reset request.'));
    } finally {
      setLoading(false);
    }
  };

  const handleResetPasswordSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (loading) return;
    if (!actionToken.trim() || !password) {
      setError('Please provide both the reset token and a new password.');
      return;
    }
    if (password.length < 8) {
      setError('New password must be at least 8 characters long.');
      return;
    }
    if (password !== confirmPassword) {
      setError('Passwords do not match.');
      return;
    }
    setLoading(true);
    setError(null);
    setNotice(null);
    try {
      const res = await apiService.resetPassword(actionToken.trim(), password);
      setPassword('');
      setConfirmPassword('');
      setNotice(res.message);
    } catch (err: any) {
      setError(String(err?.message || 'Password reset failed.'));
    } finally {
      setLoading(false);
    }
  };

  const pwStrength = evaluatePasswordStrength(password);
  const { heading, subtitle } = VIEW_HEADERS[view];

  return (
    <>
      <AuthSplitLayout heading={heading} subtitle={subtitle} ariaLabel="Authentication gateway">
        {sessionExpired && !error && (
          <div
            role="status"
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 10,
              padding: '10px 13px',
              backgroundColor: '#FFFBEB',
              border: '1px solid #FDE68A',
              borderRadius: 9,
              color: '#B45309',
              fontSize: '0.84rem',
              marginBottom: 14,
            }}
          >
            <AlertCircle size={16} style={{ flexShrink: 0 }} />
            <span>Your session has expired. Please sign in again.</span>
          </div>
        )}

        {notice && (
          <div
            role="status"
            style={{
              display: 'flex',
              alignItems: 'flex-start',
              gap: 10,
              padding: '10px 13px',
              backgroundColor: '#EFF6FF',
              border: '1px solid #BFDBFE',
              borderRadius: 9,
              color: '#1E40AF',
              fontSize: '0.84rem',
              marginBottom: 14,
            }}
          >
            <Info size={16} style={{ flexShrink: 0, marginTop: 2 }} />
            <span>{notice}</span>
          </div>
        )}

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

        {/* VIEW 1: GATEWAY */}
        {view === 'gateway' && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
            <button
              type="button"
              onClick={() => handleOAuthStart('apple')}
              className="aurora-gateway-btn aurora-gateway-apple"
            >
              <AppleIcon />
              <span>Continue with Apple</span>
            </button>

            <button
              type="button"
              onClick={() => handleOAuthStart('google')}
              className="aurora-gateway-btn aurora-gateway-google"
            >
              <GoogleIcon />
              <span>Continue with Google</span>
            </button>

            <button
              type="button"
              onClick={() => switchView('register')}
              className="aurora-gateway-btn aurora-gateway-primary"
            >
              <span>Sign up with email</span>
            </button>

            <button
              type="button"
              onClick={() => switchView('login')}
              className="aurora-gateway-btn aurora-gateway-outline"
            >
              <span>Log in</span>
            </button>
          </div>
        )}

        {/* VIEW 2: LOGIN */}
        {view === 'login' && (
          <form onSubmit={handleLoginSubmit} noValidate style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            <div>
              <label htmlFor="aurora-email" style={{ display: 'block', fontSize: '0.84rem', fontWeight: 500, color: '#334155', marginBottom: 6 }}>
                Email address
              </label>
              <input
                id="aurora-email"
                name="email"
                type="email"
                autoComplete="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="Enter your email"
                className="aurora-input"
              />
            </div>

            <div>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 }}>
                <label htmlFor="aurora-password" style={{ fontSize: '0.84rem', fontWeight: 500, color: '#334155' }}>
                  Password
                </label>
                <button
                  type="button"
                  onClick={() => switchView('forgot-password')}
                  style={{
                    border: 'none',
                    background: 'transparent',
                    color: '#2563EB',
                    fontSize: '0.8rem',
                    fontWeight: 500,
                    cursor: 'pointer',
                    padding: 0,
                  }}
                >
                  Forgot password?
                </button>
              </div>
              <div style={{ position: 'relative' }}>
                <input
                  id="aurora-password"
                  name="password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="current-password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter your password"
                  className="aurora-input"
                  style={{ paddingRight: 44 }}
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((prev) => !prev)}
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                  aria-pressed={showPassword}
                  style={{
                    position: 'absolute',
                    right: 8,
                    top: '50%',
                    transform: 'translateY(-50%)',
                    width: 32,
                    height: 32,
                    display: 'inline-flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    border: 'none',
                    background: 'transparent',
                    color: '#64748B',
                    cursor: 'pointer',
                    borderRadius: 6,
                  }}
                >
                  {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
                </button>
              </div>
            </div>

            <div>
              <label htmlFor="aurora-workspace-slug" style={{ display: 'block', fontSize: '0.84rem', fontWeight: 500, color: '#334155', marginBottom: 6 }}>
                Workspace slug (optional)
              </label>
              <input
                id="aurora-workspace-slug"
                name="workspaceSlug"
                type="text"
                autoComplete="organization"
                value={workspaceSlug}
                onChange={(e) => setWorkspaceSlug(e.target.value)}
                placeholder="e.g. aurora-primary"
                className="aurora-input"
              />
            </div>

            <button
              type="submit"
              disabled={loading}
              className="aurora-btn-primary"
              style={{ width: '100%', height: 46, borderRadius: 9 }}
            >
              {loading && <Loader2 size={16} className="aurora-spinner" />}
              <span>{loading ? 'Signing in...' : 'Sign in to workspace'}</span>
            </button>

            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: '0.83rem', paddingTop: 2 }}>
              <button
                type="button"
                onClick={() => switchView('gateway')}
                style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: 5,
                  border: 'none',
                  background: 'transparent',
                  color: '#64748B',
                  cursor: 'pointer',
                  padding: 0,
                }}
              >
                <ArrowLeft size={14} />
                <span>Back to options</span>
              </button>
              <button
                type="button"
                onClick={() => switchView('register')}
                style={{
                  border: 'none',
                  background: 'transparent',
                  color: '#2563EB',
                  fontWeight: 500,
                  cursor: 'pointer',
                  padding: 0,
                }}
              >
                Create an account
              </button>
            </div>
          </form>
        )}

        {/* VIEW 3: REGISTER */}
        {view === 'register' && (
          <form onSubmit={handleRegisterSubmit} noValidate style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
            {!capabilities.public_registration_enabled && (
              <div
                role="status"
                style={{
                  display: 'flex',
                  flexDirection: 'column',
                  gap: 8,
                  padding: '10px 12px',
                  backgroundColor: '#FFFBEB',
                  border: '1px solid #FDE68A',
                  borderRadius: 9,
                  color: '#92400E',
                  fontSize: '0.8rem',
                }}
              >
                <div style={{ display: 'flex', alignItems: 'flex-start', gap: 8 }}>
                  <ShieldCheck size={16} style={{ flexShrink: 0, marginTop: 1 }} />
                  <span>
                    Public self-registration is currently disabled by administrator policy on this server.
                  </span>
                </div>
                <button
                  type="button"
                  onClick={() => switchView('login')}
                  style={{
                    alignSelf: 'flex-start',
                    border: 'none',
                    background: 'transparent',
                    color: '#1D4ED8',
                    fontWeight: 600,
                    fontSize: '0.8rem',
                    cursor: 'pointer',
                    padding: 0,
                    textDecoration: 'underline',
                  }}
                >
                  Return to Log in
                </button>
              </div>
            )}

            <div>
              <label htmlFor="aurora-reg-name" style={{ display: 'block', fontSize: '0.84rem', fontWeight: 500, color: '#334155', marginBottom: 5 }}>
                Full name
              </label>
              <input
                id="aurora-reg-name"
                type="text"
                autoComplete="name"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Enter your full name"
                className="aurora-input"
              />
            </div>

            <div>
              <label htmlFor="aurora-reg-email" style={{ display: 'block', fontSize: '0.84rem', fontWeight: 500, color: '#334155', marginBottom: 5 }}>
                Email address
              </label>
              <input
                id="aurora-reg-email"
                type="email"
                autoComplete="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@company.com"
                className="aurora-input"
              />
            </div>

            <div>
              <label htmlFor="aurora-reg-password" style={{ display: 'block', fontSize: '0.84rem', fontWeight: 500, color: '#334155', marginBottom: 5 }}>
                Password
              </label>
              <input
                id="aurora-reg-password"
                type={showPassword ? 'text' : 'password'}
                autoComplete="new-password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Minimum 8 characters"
                className="aurora-input"
              />
              {password && (
                <div style={{ marginTop: 5 }}>
                  <div style={{ display: 'flex', gap: 4, marginBottom: 3 }}>
                    {[1, 2, 3, 4].map((step) => (
                      <span
                        key={step}
                        style={{
                          flex: 1,
                          height: 3,
                          borderRadius: 99,
                          backgroundColor: pwStrength.score >= step ? pwStrength.color : '#E2E8F0',
                        }}
                      />
                    ))}
                  </div>
                  <div style={{ fontSize: '0.75rem', color: pwStrength.color, fontWeight: 500 }}>
                    {pwStrength.label}
                  </div>
                </div>
              )}
            </div>

            <div>
              <label htmlFor="aurora-reg-confirm" style={{ display: 'block', fontSize: '0.84rem', fontWeight: 500, color: '#334155', marginBottom: 5 }}>
                Confirm password
              </label>
              <input
                id="aurora-reg-confirm"
                type={showPassword ? 'text' : 'password'}
                autoComplete="new-password"
                required
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                placeholder="Re-enter your password"
                className="aurora-input"
              />
            </div>

            <p style={{ fontSize: '0.76rem', color: '#64748B', margin: 0, lineHeight: 1.45 }}>
              By creating an account, you agree to AURORA&apos;s{' '}
              <button
                type="button"
                onClick={() => setShowPolicyModal('terms')}
                style={{ border: 'none', background: 'transparent', color: '#2563EB', padding: 0, cursor: 'pointer', textDecoration: 'underline', fontSize: '0.76rem' }}
              >
                Terms of Use
              </button>{' '}
              and{' '}
              <button
                type="button"
                onClick={() => setShowPolicyModal('privacy')}
                style={{ border: 'none', background: 'transparent', color: '#2563EB', padding: 0, cursor: 'pointer', textDecoration: 'underline', fontSize: '0.76rem' }}
              >
                Privacy Policy
              </button>
              .
            </p>

            <button
              type="submit"
              disabled={loading || !capabilities.public_registration_enabled}
              className="aurora-btn-primary"
              style={{ width: '100%', height: 46, borderRadius: 9 }}
            >
              {loading && <Loader2 size={16} className="aurora-spinner" />}
              <span>Create account</span>
            </button>

            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: '0.83rem', paddingTop: 2 }}>
              <button
                type="button"
                onClick={() => switchView('gateway')}
                style={{ display: 'inline-flex', alignItems: 'center', gap: 5, border: 'none', background: 'transparent', color: '#64748B', cursor: 'pointer', padding: 0 }}
              >
                <ArrowLeft size={14} />
                <span>Back to options</span>
              </button>
              <button
                type="button"
                onClick={() => switchView('login')}
                style={{ border: 'none', background: 'transparent', color: '#2563EB', fontWeight: 500, cursor: 'pointer', padding: 0 }}
              >
                Already have an account? Log in
              </button>
            </div>
          </form>
        )}

        {/* VIEW 4: VERIFY EMAIL */}
        {view === 'verify-email' && (
          <form onSubmit={handleVerifyEmailSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, color: '#2563EB', fontSize: '0.88rem', fontWeight: 500 }}>
              <MailCheck size={18} />
              <span>Enter your verification token to activate your account.</span>
            </div>

            <div>
              <label htmlFor="aurora-verify-token" style={{ display: 'block', fontSize: '0.84rem', fontWeight: 500, color: '#334155', marginBottom: 6 }}>
                Verification token
              </label>
              <input
                id="aurora-verify-token"
                type="text"
                value={actionToken}
                onChange={(e) => setActionToken(e.target.value)}
                placeholder="Paste verification token"
                className="aurora-input"
              />
            </div>

            <button
              type="submit"
              disabled={loading}
              className="aurora-btn-primary"
              style={{ width: '100%', height: 46, borderRadius: 9 }}
            >
              {loading && <Loader2 size={16} className="aurora-spinner" />}
              <span>Verify email</span>
            </button>

            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: '0.82rem' }}>
              <button
                type="button"
                onClick={() => void handleResendVerification()}
                style={{ border: 'none', background: 'transparent', color: '#2563EB', cursor: 'pointer', padding: 0 }}
              >
                Resend verification email
              </button>
              <button
                type="button"
                onClick={() => switchView('login')}
                style={{ border: 'none', background: 'transparent', color: '#64748B', cursor: 'pointer', padding: 0 }}
              >
                Back to Log in
              </button>
            </div>
          </form>
        )}

        {/* VIEW 5: FORGOT PASSWORD */}
        {view === 'forgot-password' && (
          <form onSubmit={handleForgotSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            <div>
              <label htmlFor="aurora-forgot-email" style={{ display: 'block', fontSize: '0.84rem', fontWeight: 500, color: '#334155', marginBottom: 6 }}>
                Email address
              </label>
              <input
                id="aurora-forgot-email"
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="Enter your account email"
                className="aurora-input"
              />
            </div>

            <button
              type="submit"
              disabled={loading}
              className="aurora-btn-primary"
              style={{ width: '100%', height: 46, borderRadius: 9 }}
            >
              {loading && <Loader2 size={16} className="aurora-spinner" />}
              <span>Send reset instructions</span>
            </button>

            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: '0.82rem' }}>
              <button
                type="button"
                onClick={() => switchView('reset-password')}
                style={{ border: 'none', background: 'transparent', color: '#2563EB', cursor: 'pointer', padding: 0 }}
              >
                Have a reset token?
              </button>
              <button
                type="button"
                onClick={() => switchView('login')}
                style={{ border: 'none', background: 'transparent', color: '#64748B', cursor: 'pointer', padding: 0 }}
              >
                Back to Log in
              </button>
            </div>
          </form>
        )}

        {/* VIEW 6: RESET PASSWORD */}
        {view === 'reset-password' && (
          <form onSubmit={handleResetPasswordSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            <div>
              <label htmlFor="aurora-reset-token" style={{ display: 'block', fontSize: '0.84rem', fontWeight: 500, color: '#334155', marginBottom: 6 }}>
                Reset token
              </label>
              <input
                id="aurora-reset-token"
                type="text"
                required
                value={actionToken}
                onChange={(e) => setActionToken(e.target.value)}
                placeholder="Paste password reset token"
                className="aurora-input"
              />
            </div>

            <div>
              <label htmlFor="aurora-reset-pw" style={{ display: 'block', fontSize: '0.84rem', fontWeight: 500, color: '#334155', marginBottom: 6 }}>
                New password
              </label>
              <input
                id="aurora-reset-pw"
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Minimum 8 characters"
                className="aurora-input"
              />
            </div>

            <div>
              <label htmlFor="aurora-reset-confirm" style={{ display: 'block', fontSize: '0.84rem', fontWeight: 500, color: '#334155', marginBottom: 6 }}>
                Confirm new password
              </label>
              <input
                id="aurora-reset-confirm"
                type="password"
                required
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                placeholder="Re-enter new password"
                className="aurora-input"
              />
            </div>

            <button
              type="submit"
              disabled={loading}
              className="aurora-btn-primary"
              style={{ width: '100%', height: 46, borderRadius: 9 }}
            >
              {loading && <Loader2 size={16} className="aurora-spinner" />}
              <span>Update password</span>
            </button>

            <div style={{ textAlign: 'center', fontSize: '0.82rem' }}>
              <button
                type="button"
                onClick={() => switchView('login')}
                style={{ border: 'none', background: 'transparent', color: '#2563EB', fontWeight: 500, cursor: 'pointer', padding: 0 }}
              >
                <CheckCircle2 size={13} style={{ display: 'inline', verticalAlign: 'middle', marginRight: 4 }} />
                Back to Log in
              </button>
            </div>
          </form>
        )}
      </AuthSplitLayout>

      {showPolicyModal && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label={showPolicyModal === 'terms' ? 'Terms of Use' : 'Privacy Policy'}
          style={{
            position: 'fixed',
            inset: 0,
            backgroundColor: 'rgba(15, 23, 42, 0.45)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            padding: 16,
            zIndex: 50,
          }}
        >
          <div style={{ maxWidth: 440, width: '100%', backgroundColor: '#FFFFFF', borderRadius: 14, padding: 24, boxShadow: '0 20px 40px rgba(15, 23, 42, 0.2)' }}>
            <h3 style={{ margin: '0 0 10px 0', fontSize: '1.1rem', color: '#101828' }}>
              {showPolicyModal === 'terms' ? 'AURORA Terms of Use' : 'AURORA Privacy Policy'}
            </h3>
            <p style={{ fontSize: '0.86rem', color: '#475569', lineHeight: 1.6, margin: '0 0 18px 0' }}>
              {showPolicyModal === 'terms'
                ? 'Access to AURORA workspaces is governed by role-based access control and dataset authorization policies. All analytical queries and administrative actions are subject to security audit logging.'
                : 'AURORA stores account email addresses, Argon2id password hashes, and workspace session metadata strictly for authentication, authorization, and security auditing.'}
            </p>
            <button type="button" onClick={() => setShowPolicyModal(null)} className="aurora-btn-primary" style={{ width: '100%', height: 44, borderRadius: 9 }}>
              Close
            </button>
          </div>
        </div>
      )}
    </>
  );
};
