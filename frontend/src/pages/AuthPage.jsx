import { useEffect, useState } from 'react';
import {
  ArrowRight,
  CheckCircle2,
  GraduationCap,
  KeyRound,
  Lock,
  Mail,
  Moon,
  Shield,
  Sparkles,
  Sun,
  User,
} from 'lucide-react';
import { api, setStoredToken } from '../api';
import { BrandMark } from '../components/ui/GlassUI';
import { useTheme } from '../context/ThemeContext';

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

export default function AuthPage({ onAuthenticated, initialError = '' }) {
  const { isDark, toggleTheme } = useTheme();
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

  return (
    <div className="min-h-screen cv-mesh-bg cv-app-shell flex flex-col lg:flex-row relative overflow-hidden">
      {/* Top-right Matte Light/Dark Switcher */}
      <button
        type="button"
        onClick={toggleTheme}
        className="fixed top-4 right-4 z-30 glass-card px-3.5 py-2 rounded-full text-xs font-semibold text-[var(--cv-ink)] inline-flex items-center gap-2 hover:scale-105 transition"
      >
        {isDark ? (
          <>
            <Sun className="w-4 h-4 text-[#D6BCCF]" />
            <span>Light Mode</span>
          </>
        ) : (
          <>
            <Moon className="w-4 h-4 text-[#3A004D]" />
            <span>Dark Mode</span>
          </>
        )}
      </button>

      {/* Subtle Matte Velvet Ambient Orbs */}
      <div className="pointer-events-none fixed -top-24 -left-24 h-80 w-80 rounded-full bg-[#D6BCCF]/45 dark:bg-[#3A004D]/55 blur-3xl" />
      <div className="pointer-events-none fixed -bottom-24 -right-24 h-80 w-80 rounded-full bg-[#9E7398]/25 dark:bg-[#8B4F67]/25 blur-3xl" />

      {/* Left Matte Velvet Glass Showcase */}
      <div className="lg:w-1/2 p-8 lg:p-14 flex items-center justify-center relative">
        <div className="w-full max-w-xl rounded-3xl bg-gradient-to-br from-[#3A004D]/92 via-[#5C2957]/88 to-[#8B4F67]/88 backdrop-blur-2xl border border-[#D6BCCF]/25 text-[#F2EAEF] p-8 lg:p-10 shadow-xl space-y-6">
          <div className="flex items-center gap-3">
            <BrandMark size={40} />
            <div>
              <div className="text-sm font-bold text-[#F2EAEF]">CareerVision</div>
              <div className="text-xs font-medium text-[#D6BCCF]">AI Career Development</div>
            </div>
          </div>

          <div>
            <h1 className="text-2xl lg:text-3xl font-bold tracking-tight text-[#F2EAEF] leading-snug">
              Evidence-Based Career Guidance &amp; Technical Preparation
            </h1>
            <p className="text-[#D6BCCF] mt-3 text-sm leading-relaxed">
              Analyze your resume, identify skill gaps, practice adaptive AI interviews, and build structured learning roadmaps in a clean matte glassmorphic studio.
            </p>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
            {[
              { title: 'Resume Analysis', desc: 'Skill extraction & role alignment' },
              { title: 'AI Interview', desc: 'Voice & text adaptive feedback' },
              { title: 'Learning & Skills', desc: 'Verification quizzes & 4-week plans' },
              { title: 'Performance Analytics', desc: 'Trends & PDF readiness reports' },
            ].map((card) => (
              <div key={card.title} className="p-3.5 rounded-xl bg-white/10 border border-[#D6BCCF]/20 backdrop-blur-md">
                <div className="font-semibold text-[#F2EAEF] flex items-center gap-1.5">
                  <CheckCircle2 className="w-3.5 h-3.5 text-[#D6BCCF] shrink-0" />
                  {card.title}
                </div>
                <div className="text-[#F2EAEF]/75 mt-1">{card.desc}</div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Right Matte Frosted Glass Auth Card */}
      <div className="lg:w-1/2 flex items-center justify-center p-6 sm:p-12">
        <div className="w-full max-w-md glass-card p-7 sm:p-8 space-y-5 cv-page-enter">
          {/* Student vs Admin Portal Switcher */}
          <div className="grid grid-cols-2 gap-2 p-1 rounded-xl bg-[var(--cv-subtle)] border border-[var(--cv-border)]">
            <button
              type="button"
              onClick={() => switchPortal('student')}
              className={`py-2 px-3 rounded-lg text-xs font-semibold inline-flex items-center justify-center gap-1.5 transition ${
                portal === 'student'
                  ? 'bg-[#8B4F67] text-[#F2EAEF]'
                  : 'text-[var(--cv-muted)] hover:text-[var(--cv-ink)]'
              }`}
            >
              <GraduationCap className="w-3.5 h-3.5" /> Student Portal
            </button>
            <button
              type="button"
              onClick={() => switchPortal('admin')}
              className={`py-2 px-3 rounded-lg text-xs font-semibold inline-flex items-center justify-center gap-1.5 transition ${
                portal === 'admin'
                  ? 'bg-[#3A004D] text-[#F2EAEF]'
                  : 'text-[var(--cv-muted)] hover:text-[var(--cv-ink)]'
              }`}
            >
              <Shield className="w-3.5 h-3.5" /> Admin Portal
            </button>
          </div>

          {portal === 'student' && (mode === 'login' || mode === 'register' || mode === 'otp') && (
            <div className={`grid ${oauthStatus.email_otp ? 'grid-cols-3' : 'grid-cols-2'} bg-slate-100/80 p-1 rounded-xl gap-1`}>
              {[
                { id: 'login', label: 'Sign In' },
                { id: 'register', label: 'Create Account' },
                ...(oauthStatus.email_otp ? [{ id: 'otp', label: 'Email Code' }] : []),
              ].map((tab) => (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => {
                    setMode(tab.id);
                    setError('');
                    setOtpRequested(false);
                  }}
                  className={`py-1.5 rounded-lg text-xs font-bold transition ${
                    mode === tab.id ? 'bg-white text-indigo-700 shadow-xs' : 'text-slate-600'
                  }`}
                >
                  {tab.label}
                </button>
              ))}
            </div>
          )}

          <div>
            <h2 className="text-xl font-bold text-slate-900">
              {portal === 'admin' && 'Administrator Sign In'}
              {portal === 'student' && mode === 'login' && 'Student Sign In'}
              {portal === 'student' && mode === 'register' && 'Create Student Account'}
              {portal === 'student' && mode === 'otp' && 'Continue with Email Code'}
              {mode === 'verify' && 'Verify your email'}
              {mode === 'forgot' && 'Recover your password'}
            </h2>
            <p className="text-xs text-slate-500 mt-1">
              {mode === 'verify'
                ? 'Enter the 6-digit verification code to confirm your student account.'
                : mode === 'forgot'
                ? 'Request a 6-digit reset code and choose a new password.'
                : mode === 'otp'
                ? 'Passwordless sign-in or instant registration using a 6-digit one-time email code.'
                : portal === 'admin'
                ? 'Authorized administrator access only (Sign-In only).'
                : oauthStatus.google || oauthStatus.github || oauthStatus.linkedin
                ? 'Sign in with a connected account, Email Code, or student credentials.'
                : 'Sign in with your student password, create a new account, or use Passwordless Email Code.'}
            </p>
          </div>

          {/* Configured OAuth 2.0 Providers (Student Portal Only — only shown when configured in .env) */}
          {portal === 'student' &&
            (mode === 'login' || mode === 'register' || mode === 'otp') &&
            [
              { id: 'google', label: 'Google', icon: <GoogleLogo />, configured: oauthStatus.google },
              { id: 'github', label: 'GitHub', icon: <GitHubLogo />, configured: oauthStatus.github },
              { id: 'linkedin', label: 'LinkedIn', icon: <LinkedInLogo />, configured: oauthStatus.linkedin },
            ].some((p) => p.configured) && (
              <div className="space-y-2.5">
                <div className="flex flex-wrap gap-2">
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
                        className="flex-1 min-w-[100px] py-2 px-3 rounded-xl border border-slate-200 bg-white/75 hover:bg-white text-xs font-semibold text-slate-800 inline-flex items-center justify-center gap-1.5 transition shadow-2xs"
                      >
                        {prov.icon}
                        <span>{prov.label}</span>
                      </button>
                    ))}
                </div>
                <div className="relative flex items-center py-0.5">
                  <div className="flex-grow border-t border-slate-200" />
                  <span className="shrink mx-2.5 text-[10px] font-bold uppercase tracking-wider text-slate-400">
                    or continue with email
                  </span>
                  <div className="flex-grow border-t border-slate-200" />
                </div>
              </div>
            )}

          {portal === 'admin' && !hasAdmin && (
            <div className="p-3 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-800 font-medium">
              Configure <code className="font-mono">CAREERVISION_ADMIN_EMAIL</code> and{' '}
              <code className="font-mono">CAREERVISION_ADMIN_PASSWORD</code> in <code className="font-mono">.env</code> and restart the server.
            </div>
          )}

          {info && (
            <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-xs text-emerald-700 font-medium">
              {info}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-3.5">
            {mode === 'register' && (
              <>
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">Full Name</label>
                  <div className="relative">
                    <User className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
                    <input
                      type="text"
                      required
                      value={form.full_name}
                      onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                      placeholder="Your full name"
                      className="w-full rounded-xl border border-slate-200 pl-9 pr-3 py-2 text-sm"
                    />
                  </div>
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-xs font-semibold text-slate-600 mb-1">Degree</label>
                    <input
                      type="text"
                      value={form.degree}
                      onChange={(e) => setForm({ ...form, degree: e.target.value })}
                      className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-600 mb-1">Grad Year</label>
                    <input
                      type="text"
                      value={form.graduation_year}
                      onChange={(e) => setForm({ ...form, graduation_year: e.target.value })}
                      className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
                    />
                  </div>
                </div>
              </>
            )}

            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Email Address</label>
              <div className="relative">
                <Mail className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
                <input
                  type="email"
                  required
                  value={form.email}
                  onChange={(e) => setForm({ ...form, email: e.target.value })}
                  placeholder="you@university.edu"
                  className="w-full rounded-xl border border-slate-200 pl-9 pr-3 py-2 text-sm"
                />
              </div>
            </div>

            {(mode === 'login' || mode === 'register') && (
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Password</label>
                <div className="relative">
                  <Lock className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
                  <input
                    type="password"
                    required
                    minLength={6}
                    value={form.password}
                    onChange={(e) => setForm({ ...form, password: e.target.value })}
                    placeholder="Minimum 6 characters"
                    className="w-full rounded-xl border border-slate-200 pl-9 pr-3 py-2 text-sm"
                  />
                </div>
              </div>
            )}

            {(mode === 'verify' || (mode === 'forgot' && resetRequested) || (mode === 'otp' && otpRequested)) && (
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">6-Digit Code</label>
                <div className="relative">
                  <KeyRound className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
                  <input
                    type="text"
                    required
                    value={code}
                    onChange={(e) => setCode(e.target.value)}
                    placeholder="123456"
                    className="w-full rounded-xl border border-slate-200 pl-9 pr-3 py-2 text-sm"
                  />
                </div>
              </div>
            )}

            {mode === 'forgot' && resetRequested && (
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">New Password</label>
                <input
                  type="password"
                  required
                  minLength={6}
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  placeholder="Minimum 6 characters"
                  className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
                />
              </div>
            )}

            {error && (
              <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-xs text-rose-700 font-medium">
                {error}
              </div>
            )}

            <button
              type="submit"
              disabled={loading}
              className="w-full py-2.5 rounded-xl bg-[#8B4F67] hover:bg-[#3A004D] dark:hover:bg-[#9E7398] text-[#F2EAEF] text-sm font-semibold transition inline-flex items-center justify-center gap-2 shadow-sm disabled:opacity-60"
            >
              <span>
                {loading
                  ? 'Please wait...'
                  : mode === 'login'
                  ? portal === 'admin'
                    ? 'Sign In to Admin Console'
                    : 'Sign In'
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

            <div className="flex items-center justify-between text-xs pt-1">
              {mode === 'login' && portal === 'student' && oauthStatus.smtp_configured && (
                <button
                  type="button"
                  onClick={() => {
                    setMode('forgot');
                    setResetRequested(false);
                    setError('');
                  }}
                  className="text-indigo-600 font-semibold hover:underline"
                >
                  Forgot password?
                </button>
              )}
              {mode === 'verify' && (
                <button type="button" onClick={onAuthenticated} className="text-slate-500 hover:underline">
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
                  className="text-slate-600 font-semibold hover:underline"
                >
                  ← Back to Sign In
                </button>
              )}
            </div>
          </form>
        </div>
      </div>
    </div>
  );
}
