import { useEffect, useState } from 'react';
import {
  ArrowRight,
  BarChart3,
  Bot,
  FileText,
  GraduationCap,
  KeyRound,
  Lock,
  Mail,
  Shield,
  Sparkles,
  User,
} from 'lucide-react';
import { api, setStoredToken } from '../api';
import { BrandMark, ThemePillToggle } from '../components/ui/GlassUI';

function GoogleLogo() {
  return (
    <svg className="w-4 h-4 shrink-0" viewBox="0 0 24 24" aria-hidden="true">
      <path fill="#4285F4" d="M23.745 12.27c0-.7-.06-1.4-.19-2.07H12v4.51h6.6c-.29 1.52-1.14 2.82-2.4 3.68v3.05h3.88c2.27-2.09 3.665-5.17 3.665-9.17Z" />
      <path fill="#34A853" d="M12 24c3.24 0 5.95-1.08 7.93-2.91l-3.88-3.05c-1.08.72-2.45 1.16-4.05 1.16-3.12 0-5.77-2.11-6.72-4.96H1.29v3.14C3.26 21.3 7.31 24 12 24Z" />
      <path fill="#FBBC05" d="M5.28 14.24c-.24-.72-.38-1.49-.38-2.24s.14-1.52.38-2.24V6.62H1.29C.47 8.24 0 10.06 0 12s.47 3.76 1.29 5.38l3.99-3.14Z" />
      <path fill="#EA4335" d="M12 4.75c1.77 0 3.35.61 4.6 1.8l3.42-3.42C17.95 1.19 15.24 0 12 0 7.31 0 3.26 2.7 1.29 6.62l3.99 3.14c.95-2.85 3.6-4.96 6.72-4.96Z" />
    </svg>
  );
}

function GitHubLogo() {
  return (
    <svg className="w-4 h-4 shrink-0 fill-current" viewBox="0 0 24 24" aria-hidden="true">
      <path d="M12 .297c-6.63 0-12 5.373-12 12 0 5.303 3.438 9.8 8.205 11.385.6.113.82-.258.82-.577 0-.285-.01-1.04-.015-2.04-3.338.724-4.042-1.61-4.042-1.61C4.422 18.07 3.633 17.7 3.633 17.7c-1.087-.744.084-.729.084-.729 1.205.084 1.838 1.236 1.838 1.236 1.07 1.835 2.809 1.305 3.495.998.108-.776.417-1.305.76-1.605-2.665-.3-5.466-1.332-5.466-5.93 0-1.31.465-2.38 1.235-3.22-.135-.303-.54-1.523.105-3.176 0 0 1.005-.322 3.3 1.23.96-.267 1.98-.399 3-.405 1.02.006 2.04.138 3 .405 2.28-1.552 3.285-1.23 3.285-1.23.645 1.653.24 2.873.12 3.176.765.84 1.23 1.91 1.23 3.22 0 4.61-2.805 5.625-5.475 5.92.42.36.81 1.096.81 2.22 0 1.606-.015 2.896-.015 3.286 0 .315.21.69.825.57C20.565 22.092 24 17.592 24 12.297c0-6.627-5.373-12-12-12" />
    </svg>
  );
}

function LinkedInLogo() {
  return (
    <svg className="w-4 h-4 shrink-0" viewBox="0 0 24 24" fill="#0A66C2" aria-hidden="true">
      <path d="M20.447 20.452h-3.554v-5.569c0-1.328-.027-3.037-1.852-3.037-1.853 0-2.136 1.445-2.136 2.939v5.667H9.351V9h3.414v1.561h.046c.477-.9 1.637-1.85 3.37-1.85 3.601 0 4.267 2.37 4.267 5.455v6.286zM5.337 7.433a2.062 2.062 0 0 1-2.063-2.065 2.064 2.064 0 1 1 2.063 2.065zm1.782 13.019H3.555V9h3.564v11.452zM22.225 0H1.771C.792 0 0 .774 0 1.729v20.542C0 23.227.792 24 1.771 24h20.451C23.2 24 24 23.227 24 22.271V1.729C24 .774 23.2 0 22.222 0h.003z" />
    </svg>
  );
}

const FEATURE_CARDS = [
  {
    title: 'Resume Analysis',
    desc: 'Score completeness, surface missing skills and get line-level fixes.',
    icon: FileText,
  },
  {
    title: 'AI Interview',
    desc: 'Practice by voice or text with rubric feedback after every answer.',
    icon: Bot,
  },
  {
    title: 'Learning & Skills',
    desc: 'Verify what you know and follow a roadmap to close the gaps.',
    icon: GraduationCap,
  },
  {
    title: 'Performance Analytics',
    desc: 'Six separate competency scores, tracked across every session.',
    icon: BarChart3,
  },
];

export default function AuthPage({ onAuthenticated, initialError = '' }) {
  const [portal, setPortal] = useState('student'); // 'student' | 'admin'
  const [mode, setMode] = useState('login'); // 'login' | 'register' | 'verify' | 'forgot' | 'otp'
  const [hasAdmin, setHasAdmin] = useState(true);
  const [oauthStatus, setOauthStatus] = useState({
    google: false,
    github: false,
    linkedin: false,
    email_otp: false,
    smtp_configured: false,
  });

  const [form, setForm] = useState({
    email: '',
    password: '',
    full_name: '',
    degree: 'B.Tech Computer Science & Engineering',
    graduation_year: '2026',
  });
  const [code, setCode] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [resetRequested, setResetRequested] = useState(false);
  const [otpRequested, setOtpRequested] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(initialError);
  const [info, setInfo] = useState('');

  useEffect(() => {
    Promise.all([api.getAdminStatus(), api.getOauthProviders()])
      .then(([admRes, oauthRes]) => {
        setHasAdmin(Boolean(admRes.has_admin));
        setOauthStatus(oauthRes || { google: false, github: false, linkedin: false, email_otp: true });
      })
      .catch(() => {
        setHasAdmin(true);
      });
  }, []);

  const switchPortal = (nextPortal) => {
    setPortal(nextPortal);
    setError('');
    setInfo('');
    setOtpRequested(false);
    setResetRequested(false);
    setMode('login');
  };

  const handleOauthStart = async (provider) => {
    setError('');
    setInfo('');
    setLoading(true);
    try {
      const res = await api.startOauth(provider);
      if (res?.url) {
        window.location.href = res.url;
      }
    } catch (err) {
      setError(err.message);
      setLoading(false);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError('');
    setInfo('');
    try {
      if (mode === 'register') {
        const res = await api.register(form);
        setStoredToken(res.token);
        if (res.email_sent) {
          setInfo('Account created! Please check your inbox for a 6-digit verification code.');
          setMode('verify');
        } else {
          onAuthenticated();
        }
      } else if (mode === 'login') {
        const res = await api.login({ email: form.email, password: form.password, portal });
        setStoredToken(res.token);
        onAuthenticated();
      } else if (mode === 'otp') {
        if (!otpRequested) {
          await api.requestEmailOtp(form.email);
          setOtpRequested(true);
          setInfo('We sent a 6-digit sign-in code to your email inbox.');
        } else {
          const res = await api.verifyEmailOtp(form.email, code, form.full_name);
          setStoredToken(res.token);
          onAuthenticated();
        }
      } else if (mode === 'verify') {
        await api.verifyEmail(form.email, code);
        onAuthenticated();
      } else if (mode === 'forgot') {
        if (!resetRequested) {
          await api.forgotPassword(form.email);
          setResetRequested(true);
          setInfo('If an account exists for that email, a recovery code has been sent to your inbox.');
        } else {
          await api.resetPassword(form.email, code, newPassword);
          setInfo('Password updated! You can now sign in with your new password.');
          setMode('login');
          setResetRequested(false);
        }
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const studentTabs = [
    { id: 'login', label: 'Sign In' },
    { id: 'register', label: 'Create Account' },
    ...(oauthStatus.email_otp ? [{ id: 'otp', label: 'Email Code' }] : []),
  ];

  const anyOauthConfigured = oauthStatus.google || oauthStatus.github || oauthStatus.linkedin;

  return (
    <div className="min-h-screen cv-mesh-bg cv-app-shell flex items-center justify-center px-4 py-10 sm:px-8 lg:px-14 relative overflow-hidden">
      {/* Top-right Light/Dark Glass Pill Toggle */}
      <ThemePillToggle className="fixed top-5 right-6 z-30" />

      {/* Animated Drifting Pastel Orbs */}
      <div className="pointer-events-none fixed -top-24 -left-24 h-96 w-96 rounded-full bg-[#B4B2FF]/45 dark:bg-[#6344F5]/30 blur-3xl cv-orb-drift" />
      <div className="pointer-events-none fixed -bottom-24 -right-24 h-96 w-96 rounded-full bg-[#A5EBF2]/45 dark:bg-[#2DA5C2]/22 blur-3xl cv-orb-drift" />

      <div className="w-full max-w-6xl mx-auto grid grid-cols-1 lg:grid-cols-12 gap-8 lg:gap-12 items-center relative z-10">
        {/* Left Frosted Glass Showcase Card */}
        <div className="lg:col-span-7 glass-card !rounded-[30px] p-7 sm:p-10 space-y-7 cv-stagger-1">
          {/* Header Row: Brand */}
          <div className="flex items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <BrandMark size={40} />
              <div>
                <div className="text-base font-bold tracking-tight text-[var(--cv-ink)]">
                  Career<span className="text-[var(--cv-accent)]">Vision</span>
                </div>
                <div className="text-[10px] font-bold uppercase tracking-[0.14em] text-[var(--cv-muted)]">
                  Career Intelligence
                </div>
              </div>
            </div>
          </div>

          {/* Tag Badge */}
          <div>
            <span className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full bg-[var(--cv-input-bg)] border border-[var(--cv-border)] text-xs font-semibold text-[var(--cv-ink)] shadow-2xs">
              <Sparkles className="w-3.5 h-3.5 text-[var(--cv-accent)]" />
              AI Career Intelligence &amp; Technical Readiness
            </span>
          </div>

          {/* Editorial Headline + Subtitle */}
          <div className="space-y-3">
            <h1 className="text-4xl sm:text-5xl font-extrabold tracking-tight text-[var(--cv-ink)] leading-[1.08]">
              See where your career is headed,{' '}
              <span className="font-serif-display italic font-normal text-[var(--cv-accent)] text-[1.08em]">
                clearly.
              </span>
            </h1>
            <p className="text-sm sm:text-base text-[var(--cv-muted)] max-w-xl leading-relaxed">
              One workspace to analyze your resume, rehearse interviews, prove your skills and measure how ready you are.
            </p>
          </div>

          {/* 2x2 Feature Cards */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5 pt-1">
            {FEATURE_CARDS.map((card) => {
              const Icon = card.icon;
              return (
                <div
                  key={card.title}
                  className="p-4 rounded-2xl bg-[var(--cv-subtle)] border border-[var(--cv-border)] backdrop-blur-lg hover:-translate-y-0.5 hover:border-[var(--cv-accent)]/35 transition-all duration-200 shadow-2xs"
                >
                  <div className="h-9 w-9 rounded-xl bg-[var(--cv-soft)] text-[var(--cv-accent)] flex items-center justify-center mb-3">
                    <Icon className="w-4 h-4" />
                  </div>
                  <div className="text-sm font-bold text-[var(--cv-ink)]">{card.title}</div>
                  <p className="text-xs text-[var(--cv-muted)] mt-1 leading-relaxed">{card.desc}</p>
                </div>
              );
            })}
          </div>
        </div>

        {/* Right Frosted Glass Auth Card */}
        <div className="lg:col-span-5 flex justify-center cv-stagger-2">
          <div className="w-full max-w-md glass-card !rounded-[30px] p-7 sm:p-8 space-y-5">
            {/* Student vs Admin Portal Pill Switcher */}
            <div className="grid grid-cols-2 gap-1.5 p-1 rounded-full bg-[var(--cv-soft)] border border-[var(--cv-border)]">
              <button
                type="button"
                onClick={() => switchPortal('student')}
                className={`py-2 px-3 rounded-full text-xs font-semibold inline-flex items-center justify-center gap-1.5 transition-all duration-200 ${
                  portal === 'student'
                    ? 'bg-gradient-to-r from-[#6344F5] to-[#8B5CF6] text-white shadow-sm'
                    : 'text-[var(--cv-muted)] hover:text-[var(--cv-ink)]'
                }`}
              >
                <GraduationCap className="w-3.5 h-3.5" /> Student Portal
              </button>
              <button
                type="button"
                onClick={() => switchPortal('admin')}
                className={`py-2 px-3 rounded-full text-xs font-semibold inline-flex items-center justify-center gap-1.5 transition-all duration-200 ${
                  portal === 'admin'
                    ? 'bg-gradient-to-r from-[#6344F5] to-[#8B5CF6] text-white shadow-sm'
                    : 'text-[var(--cv-muted)] hover:text-[var(--cv-ink)]'
                }`}
              >
                <Shield className="w-3.5 h-3.5" /> Admin Portal
              </button>
            </div>

            <div>
              <h2 className="text-2xl font-bold tracking-tight text-[var(--cv-ink)]">
                {portal === 'admin' && 'Administrator sign in'}
                {portal === 'student' && mode === 'login' && 'Welcome back'}
                {portal === 'student' && mode === 'register' && 'Create your account'}
                {portal === 'student' && mode === 'otp' && 'Continue with Email Code'}
                {mode === 'verify' && 'Verify your email'}
                {mode === 'forgot' && 'Recover your password'}
              </h2>
              <p className="text-xs text-[var(--cv-muted)] mt-1">
                {mode === 'verify'
                  ? 'Enter the 6-digit verification code to confirm your student account.'
                  : mode === 'forgot'
                  ? 'Request a 6-digit reset code and choose a new password.'
                  : mode === 'otp'
                  ? 'Passwordless sign-in or instant registration using a 6-digit email code.'
                  : portal === 'admin'
                  ? 'Authorized administrator access only (Sign-In only).'
                  : 'Continue building your career readiness.'}
              </p>
            </div>

            {/* Clean Underline Auth Tabs */}
            {portal === 'student' && (mode === 'login' || mode === 'register' || mode === 'otp') && (
              <div className="flex items-center gap-5 border-b border-[var(--cv-border)]">
                {studentTabs.map((tab) => {
                  const active = mode === tab.id;
                  return (
                    <button
                      key={tab.id}
                      type="button"
                      onClick={() => {
                        setMode(tab.id);
                        setError('');
                        setOtpRequested(false);
                      }}
                      className={`pb-2.5 text-xs font-bold border-b-2 -mb-px transition-all ${
                        active
                          ? 'border-[var(--cv-accent)] text-[var(--cv-ink)]'
                          : 'border-transparent text-[var(--cv-muted)] hover:text-[var(--cv-ink)]'
                      }`}
                    >
                      {tab.label}
                    </button>
                  );
                })}
              </div>
            )}

            {portal === 'admin' && !hasAdmin && (
              <div className="p-3 rounded-2xl bg-amber-50 border border-amber-200 text-xs text-amber-800 font-medium">
                Configure <code className="font-mono">CAREERVISION_ADMIN_EMAIL</code> and{' '}
                <code className="font-mono">CAREERVISION_ADMIN_PASSWORD</code> in <code className="font-mono">.env</code> and restart the server.
              </div>
            )}

            {info && (
              <div className="p-3 rounded-2xl bg-emerald-50 border border-emerald-200 text-xs text-emerald-700 font-medium">
                {info}
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-3.5">
              {mode === 'register' && (
                <>
                  <div>
                    <label className="block text-xs font-semibold text-[var(--cv-ink)] mb-1">Full Name</label>
                    <div className="relative">
                      <User className="w-4 h-4 text-[var(--cv-muted)] absolute left-3.5 top-2.5" />
                      <input
                        type="text"
                        required
                        value={form.full_name}
                        onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                        placeholder="Your full name"
                        className="w-full rounded-full border pl-10 pr-4 py-2.5 text-sm"
                      />
                    </div>
                  </div>
                  <div className="grid grid-cols-2 gap-3">
                    <div>
                      <label className="block text-xs font-semibold text-[var(--cv-ink)] mb-1">Degree</label>
                      <input
                        type="text"
                        value={form.degree}
                        onChange={(e) => setForm({ ...form, degree: e.target.value })}
                        className="w-full rounded-full border px-3.5 py-2 text-xs"
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-semibold text-[var(--cv-ink)] mb-1">Grad Year</label>
                      <input
                        type="text"
                        value={form.graduation_year}
                        onChange={(e) => setForm({ ...form, graduation_year: e.target.value })}
                        className="w-full rounded-full border px-3.5 py-2 text-xs"
                      />
                    </div>
                  </div>
                </>
              )}

              <div>
                <label className="block text-xs font-semibold text-[var(--cv-ink)] mb-1">Email address</label>
                <div className="relative">
                  <Mail className="w-4 h-4 text-[var(--cv-muted)] absolute left-3.5 top-3" />
                  <input
                    type="email"
                    required
                    value={form.email}
                    onChange={(e) => setForm({ ...form, email: e.target.value })}
                    placeholder="you@college.edu"
                    className="w-full rounded-full border pl-10 pr-4 py-2.5 text-sm"
                  />
                </div>
              </div>

              {(mode === 'login' || mode === 'register') && (
                <div>
                  <label className="block text-xs font-semibold text-[var(--cv-ink)] mb-1">Password</label>
                  <div className="relative">
                    <Lock className="w-4 h-4 text-[var(--cv-muted)] absolute left-3.5 top-3" />
                    <input
                      type="password"
                      required
                      minLength={6}
                      value={form.password}
                      onChange={(e) => setForm({ ...form, password: e.target.value })}
                      placeholder="At least 6 characters"
                      className="w-full rounded-full border pl-10 pr-4 py-2.5 text-sm"
                    />
                  </div>
                </div>
              )}

              {(mode === 'verify' || (mode === 'forgot' && resetRequested) || (mode === 'otp' && otpRequested)) && (
                <div>
                  <label className="block text-xs font-semibold text-[var(--cv-ink)] mb-1">6-Digit Code</label>
                  <div className="relative">
                    <KeyRound className="w-4 h-4 text-[var(--cv-muted)] absolute left-3.5 top-3" />
                    <input
                      type="text"
                      required
                      value={code}
                      onChange={(e) => setCode(e.target.value)}
                      placeholder="123456"
                      className="w-full rounded-full border pl-10 pr-4 py-2.5 text-sm"
                    />
                  </div>
                </div>
              )}

              {mode === 'forgot' && resetRequested && (
                <div>
                  <label className="block text-xs font-semibold text-[var(--cv-ink)] mb-1">New Password</label>
                  <input
                    type="password"
                    required
                    minLength={6}
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                    placeholder="Minimum 6 characters"
                    className="w-full rounded-full border px-4 py-2.5 text-sm"
                  />
                </div>
              )}

              {mode === 'login' && portal === 'student' && (
                <div className="flex justify-end">
                  <button
                    type="button"
                    onClick={() => {
                      if (oauthStatus.smtp_configured) {
                        setMode('forgot');
                        setResetRequested(false);
                        setError('');
                      } else {
                        setInfo('Configure SMTP in .env or contact an administrator to reset your password.');
                      }
                    }}
                    className="text-xs font-semibold text-[var(--cv-accent)] hover:underline"
                  >
                    Forgot password?
                  </button>
                </div>
              )}

              {error && (
                <div className="p-3 rounded-2xl bg-rose-50 border border-rose-200 text-xs text-rose-700 font-medium">
                  {error}
                </div>
              )}

              <button
                type="submit"
                disabled={loading}
                className="w-full py-3 rounded-full bg-gradient-to-r from-[#6344F5] via-[#754DFB] to-[#8B5CF6] hover:brightness-105 hover:-translate-y-0.5 text-white text-sm font-semibold transition-all duration-200 inline-flex items-center justify-center gap-2 shadow-[0_12px_26px_-10px_rgba(99,68,245,0.65)] disabled:opacity-60"
              >
                <span>
                  {loading
                    ? 'Please wait...'
                    : mode === 'login'
                    ? portal === 'admin'
                      ? 'Sign in to Admin Console'
                      : 'Sign in'
                    : mode === 'register'
                    ? 'Create Student Account'
                    : mode === 'otp'
                    ? otpRequested
                      ? 'Verify Code & Sign In'
                      : 'Send 6-Digit Sign-In Code'
                    : mode === 'verify'
                    ? 'Verify & Continue'
                    : resetRequested
                    ? 'Reset Password'
                    : 'Send Recovery Code'}
                </span>
                <ArrowRight className="w-4 h-4" />
              </button>

              {(mode === 'verify' || mode === 'forgot') && (
                <div className="flex items-center justify-between text-xs pt-1">
                  {mode === 'verify' && (
                    <button type="button" onClick={onAuthenticated} className="text-[var(--cv-muted)] hover:underline">
                      Verify later →
                    </button>
                  )}
                  {mode === 'forgot' && (
                    <button
                      type="button"
                      onClick={() => {
                        setMode('login');
                        setError('');
                      }}
                      className="text-[var(--cv-ink)] font-semibold hover:underline"
                    >
                      ← Back to Sign In
                    </button>
                  )}
                </div>
              )}
            </form>

            {/* OAuth Continue With Row */}
            {portal === 'student' && (mode === 'login' || mode === 'register' || mode === 'otp') && anyOauthConfigured && (
              <div className="space-y-3 pt-1">
                <div className="relative flex items-center">
                  <div className="flex-grow border-t border-[var(--cv-border)]" />
                  <span className="shrink mx-3 text-[11px] font-medium text-[var(--cv-muted)]">or continue with</span>
                  <div className="flex-grow border-t border-[var(--cv-border)]" />
                </div>
                <div className="grid grid-cols-3 gap-2">
                  {[
                    { id: 'google', label: 'Google', icon: <GoogleLogo />, configured: oauthStatus.google },
                    { id: 'github', label: 'GitHub', icon: <GitHubLogo />, configured: oauthStatus.github },
                    { id: 'linkedin', label: 'LinkedIn', icon: <LinkedInLogo />, configured: oauthStatus.linkedin },
                  ]
                    .filter((p) => p.configured)
                    .map((prov) => (
                      <button
                        key={prov.id}
                        type="button"
                        disabled={loading}
                        onClick={() => handleOauthStart(prov.id)}
                        className="py-2 px-3 rounded-full border border-[var(--cv-border)] bg-[var(--cv-input-bg)] hover:bg-[var(--cv-soft)] text-xs font-semibold text-[var(--cv-ink)] inline-flex items-center justify-center gap-1.5 transition shadow-2xs"
                      >
                        {prov.icon}
                        <span>{prov.label}</span>
                      </button>
                    ))}
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
