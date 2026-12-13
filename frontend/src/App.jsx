import { useEffect, useState } from 'react';
import { api, getStoredToken, setStoredToken } from './api';
import LiveExamShell from './components/LiveExamShell';
import Sidebar from './components/Sidebar';
import AiInterviewerPage from './pages/AiInterviewerPage';
import AnalyticsPage from './pages/AnalyticsPage';
import AuthPage from './pages/AuthPage';
import CareerIntelligencePage from './pages/CareerIntelligencePage';
import CodingArenaPage from './pages/CodingArenaPage';
import CombinedInterviewPage from './pages/CombinedInterviewPage';
import DashboardPage from './pages/DashboardPage';
import LearningIntelligencePage from './pages/LearningIntelligencePage';
import OnboardingSurvey from './pages/OnboardingSurvey';
import ProctoringPage from './pages/ProctoringPage';
import SkillIntelligencePage from './pages/SkillIntelligencePage';

export default function App() {
  const [token, setToken] = useState(() => getStoredToken());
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
        onAuthenticated={() => {
          setToken(getStoredToken());
        }}
      />
    );
  }

  if (error) {
    return (
      <div className="min-h-screen flex items-center justify-center p-6 bg-slate-50">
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
      <div className="min-h-screen flex items-center justify-center bg-slate-50 text-sm font-medium text-slate-500">
        Loading your CareerVision workspace...
      </div>
    );
  }

  // New users without a resume or completed survey get the 2-path onboarding flow
  if (!data.latest_resume && !data.profile?.onboarding_completed) {
    return <OnboardingSurvey data={data} onCompleted={() => refresh(true)} />;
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
    <div className="min-h-screen flex bg-slate-50 text-slate-900">
      <Sidebar
        activePage={activePage}
        onNavigate={setActivePage}
        profile={data.profile}
        user={data.user}
        latestResume={data.latest_resume}
        skillCount={data.skill_ledger?.length || 0}
        onLogout={handleLogout}
      />
      <main className="flex-1 min-w-0 p-6 lg:p-8 max-w-7xl mx-auto">
        {activePage === 'dashboard' && (
          <DashboardPage data={data} onRefresh={refresh} onNavigate={setActivePage} />
        )}
        {activePage === 'career' && <CareerIntelligencePage data={data} onRefresh={refresh} />}
        {activePage === 'skills' && <SkillIntelligencePage data={data} onRefresh={refresh} />}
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
  );
}
