import { useEffect, useState } from 'react';
import { api, getStoredToken, setStoredToken } from './api';
import { GoogleDotsLoader } from './components/CareerDoodles';
import LiveExamShell from './components/LiveExamShell';
import Sidebar from './components/Sidebar';
import TopNavbar from './components/TopNavbar';
import AiInterviewerPage from './pages/AiInterviewerPage';
import AdminPage from './pages/AdminPage';
import AnalyticsPage from './pages/AnalyticsPage';
import AuthPage from './pages/AuthPage';
import CareerIntelligencePage from './pages/CareerIntelligencePage';
import CodingArenaPage from './pages/CodingArenaPage';
import CombinedInterviewPage from './pages/CombinedInterviewPage';
import DashboardPage from './pages/DashboardPage';
import LearningIntelligencePage from './pages/LearningIntelligencePage';
import OnboardingSurvey from './pages/OnboardingSurvey';
import ProctoringPage from './pages/ProctoringPage';
import ProfileSettingsPage from './pages/ProfileSettingsPage';
import SkillIntelligencePage from './pages/SkillIntelligencePage';

export default function App() {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [oauthError, setOauthError] = useState(() => {
    const params = new URLSearchParams(window.location.search);
    return params.get('oauth_error') || '';
  });
  const [token, setToken] = useState(() => {
    const params = new URLSearchParams(window.location.search);
    const oauthTok = params.get('oauth_token');
    if (oauthTok) {
      setStoredToken(oauthTok);
      window.history.replaceState({}, document.title, window.location.pathname);
      return oauthTok;
    }
    if (params.get('oauth_error')) {
      window.history.replaceState({}, document.title, window.location.pathname);
    }
    return getStoredToken();
  });
  const [activePage, setActivePage] = useState('dashboard');
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(Boolean(getStoredToken()));
  const [error, setError] = useState('');
  const [activeExamConfig, setActiveExamConfig] = useState(null);

  const refresh = async (silent = false) => {
    if (!getStoredToken()) {
      setToken('');
      setData(null);
      setLoading(false);
      return;
    }
    if (!silent && !data) {
      setLoading(true);
    }
    try {
      const boot = await api.bootstrap();
      setData(boot);
      if (boot?.user?.role === 'admin') {
        setActivePage((prev) => (prev.startsWith('admin_') ? prev : 'admin_overview'));
      } else {
        setActivePage((prev) => (prev.startsWith('admin') ? 'dashboard' : prev));
      }
      setToken(getStoredToken());
      setError('');
    } catch (err) {
      if (!getStoredToken()) {
        setToken('');
        setData(null);
      } else {
        setError(err.message || 'Unable to connect to CareerVision FastAPI backend.');
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const onUnauthorized = () => {
      setToken('');
      setData(null);
      setActiveExamConfig(null);
      setLoading(false);
    };
    window.addEventListener('cv-unauthorized', onUnauthorized);
    if (token) {
      refresh();
    } else {
      setLoading(false);
    }
    return () => window.removeEventListener('cv-unauthorized', onUnauthorized);
  }, [token]);

  const handleLogout = async () => {
    try {
      await api.logout();
    } catch {
      // ignore
    }
    setStoredToken('');
    setToken('');
    setData(null);
    setActiveExamConfig(null);
    setActivePage('dashboard');
  };

  if (!token) {
    return (
      <AuthPage
        initialError={oauthError}
        onAuthenticated={() => {
          setOauthError('');
          setToken(getStoredToken());
        }}
      />
    );
  }

  if (error) {
    return (
      <div className="min-h-screen cv-mesh-bg cv-app-shell flex items-center justify-center p-6">
        <div className="max-w-md w-full bg-white border border-rose-200 rounded-2xl p-6 shadow-sm space-y-3">
          <h2 className="text-lg font-bold text-rose-700">Connection Error</h2>
          <p className="text-sm text-slate-600">{error}</p>
          <div className="flex gap-2">
            <button onClick={refresh} className="px-4 py-2 rounded-xl bg-indigo-600 text-white text-sm font-semibold">
              Retry
            </button>
            <button onClick={handleLogout} className="px-4 py-2 rounded-xl border border-slate-200 text-sm font-semibold">
              Back to Login
            </button>
          </div>
        </div>
      </div>
    );
  }

  if (loading || !data) {
    return (
      <div className="min-h-screen cv-mesh-bg cv-app-shell flex items-center justify-center p-6">
        <GoogleDotsLoader label="Preparing your CareerVision workspace..." />
      </div>
    );
  }

  const isAdmin = data.user?.role === 'admin';

  // Dedicated Modular Admin Workspace (no student onboarding survey or student modules)
  if (isAdmin) {
    const adminTab = activePage.startsWith('admin_') ? activePage : 'admin_overview';
    return (
      <div className="min-h-screen flex cv-mesh-bg cv-app-shell text-slate-900">
        <Sidebar
          activePage={adminTab}
          onNavigate={setActivePage}
          profile={data.profile}
          user={data.user}
          latestResume={null}
          skillCount={0}
          onLogout={handleLogout}
          mobileOpen={mobileMenuOpen}
          onCloseMobile={() => setMobileMenuOpen(false)}
        />
        <div className="flex-1 min-w-0 flex flex-col">
          <TopNavbar
            user={data.user}
            profile={data.profile}
            recentActivity={data.recent_activity || []}
            onNavigate={setActivePage}
            onLogout={handleLogout}
            onOpenMobileMenu={() => setMobileMenuOpen(true)}
          />
          <main key={adminTab} className="flex-1 min-w-0 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto cv-page-enter">
            <AdminPage activeTab={adminTab} onNavigate={setActivePage} />
          </main>
        </div>
      </div>
    );
  }

  // New students without a resume or completed survey get the 2-path onboarding flow
  if (!data.latest_resume && !data.profile?.onboarding_completed) {
    return (
      <div className="min-h-screen cv-mesh-bg cv-app-shell">
        <OnboardingSurvey data={data} onCompleted={() => refresh(true)} />
      </div>
    );
  }

  // Fullscreen distraction-free proctored exam mode (hides sidebar completely)
  if (activeExamConfig) {
    return (
      <LiveExamShell
        config={activeExamConfig}
        onRefresh={() => refresh(true)}
        onExitExam={(targetPage = 'analytics') => {
          setActiveExamConfig(null);
          setActivePage(targetPage);
          refresh(true);
        }}
      />
    );
  }

  return (
    <div className="min-h-screen flex cv-mesh-bg cv-app-shell text-[var(--cv-ink)]">
      <Sidebar
        activePage={activePage}
        onNavigate={setActivePage}
        profile={data.profile}
        user={data.user}
        latestResume={data.latest_resume}
        skillCount={data.skill_ledger?.length || 0}
        onLogout={handleLogout}
        mobileOpen={mobileMenuOpen}
        onCloseMobile={() => setMobileMenuOpen(false)}
      />
      <div className="flex-1 min-w-0 flex flex-col">
        <TopNavbar
          user={data.user}
          profile={data.profile}
          recentActivity={data.recent_activity || []}
          onNavigate={setActivePage}
          onLogout={handleLogout}
          onOpenMobileMenu={() => setMobileMenuOpen(true)}
        />
        <main key={activePage} className="flex-1 min-w-0 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto cv-page-enter">
          {activePage === 'dashboard' && (
            <DashboardPage data={data} onRefresh={refresh} onNavigate={setActivePage} />
          )}
          {activePage === 'profile' && (
            <ProfileSettingsPage data={data} onRefresh={refresh} onNavigate={setActivePage} mode="profile" />
          )}
          {activePage === 'settings' && (
            <ProfileSettingsPage data={data} onRefresh={refresh} onNavigate={setActivePage} mode="settings" />
          )}
          {activePage === 'resume' && (
            <CareerIntelligencePage data={data} onRefresh={refresh} initialTab="resume" />
          )}
          {activePage === 'career' && (
            <CareerIntelligencePage data={data} onRefresh={refresh} initialTab="recommendations" />
          )}
          {activePage === 'skills' && (
            <SkillIntelligencePage data={data} onRefresh={refresh} onNavigate={setActivePage} />
          )}
          {activePage === 'learning' && (
            <LearningIntelligencePage data={data} onNavigate={setActivePage} />
          )}
          {activePage === 'interview' && <AiInterviewerPage data={data} onRefresh={refresh} />}
          {activePage === 'proctoring' && (
            <ProctoringPage data={data} onLaunchExam={(cfg) => setActiveExamConfig(cfg)} />
          )}
          {activePage === 'coding' && <CodingArenaPage onRefresh={refresh} />}
          {activePage === 'combined' && (
            <CombinedInterviewPage
              data={data}
              onRefresh={refresh}
              onLaunchExam={(cfg) => setActiveExamConfig(cfg)}
            />
          )}
          {activePage === 'analytics' && <AnalyticsPage />}
        </main>
      </div>
    </div>
  );
}
