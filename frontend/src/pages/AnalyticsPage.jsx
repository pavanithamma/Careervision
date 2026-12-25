import { useEffect, useState } from 'react';
import { BarChart3, Download, FileText, TrendingUp } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '../api';
import { useTheme } from '../context/ThemeContext';

export default function AnalyticsPage() {
  const { isDark } = useTheme();
  const [analytics, setAnalytics] = useState(null);
  const [downloadingPdf, setDownloadingPdf] = useState(false);

  useEffect(() => {
    api.getAnalytics().then(setAnalytics);
  }, []);

  if (!analytics) {
    return <div className="text-sm text-slate-500">Loading performance analytics...</div>;
  }

  const sc = analytics.scorecards;
  const trends = analytics.trends || { interview_trend: [], coding_trend: [] };

  const cards = [
    {
      title: 'Career Alignment',
      value: `${sc.career_alignment.score}%`,
      sub: sc.career_alignment.label,
      note: sc.career_alignment.note,
      accent: 'text-[var(--cv-ink)]',
    },
    {
      title: 'Skill Proficiency (Verified Ratio)',
      value: `${sc.skill_proficiency.score}%`,
      sub: `${sc.skill_proficiency.demonstrated_count} demonstrated / ${sc.skill_proficiency.claimed_count} claimed`,
      note: sc.skill_proficiency.note,
      accent: 'text-[var(--cv-accent)]',
    },
    {
      title: 'Interview Score',
      value: sc.interview_score.score !== null ? `${sc.interview_score.score}/100` : '—',
      sub: `${sc.interview_score.sessions_count} evaluated session(s)`,
      note: sc.interview_score.note,
      accent: 'text-[var(--cv-ink)]',
    },
    {
      title: 'DSA Coding Score',
      value: sc.coding_score.score !== null ? `${sc.coding_score.score}%` : '—',
      sub: `${sc.coding_score.problems_solved} problem(s) solved (${sc.coding_score.submissions_count} runs)`,
      note: sc.coding_score.note,
      accent: 'text-[var(--cv-accent)]',
    },
    {
      title: 'Communication Feedback',
      value: sc.communication_feedback.score !== null ? `${sc.communication_feedback.score}/100` : '—',
      sub: 'Clarity & structure average',
      note: sc.communication_feedback.note,
      accent: 'text-[var(--cv-ink)]',
    },
    {
      title: 'Session Integrity (Review Events)',
      value: `${sc.session_integrity.review_events} flag(s)`,
      sub: `${sc.session_integrity.total_events} total logged event(s)`,
      note: sc.session_integrity.note,
      accent: 'text-[var(--cv-accent)]',
    },
  ];

  const chartData = [
    { metric: 'Career Fit', score: sc.career_alignment.score || 0 },
    { metric: 'Skill Verified', score: sc.skill_proficiency.score || 0 },
    { metric: 'Interview', score: sc.interview_score.score || 0 },
    { metric: 'DSA Coding', score: sc.coding_score.score || 0 },
    { metric: 'Communication', score: sc.communication_feedback.score || 0 },
  ];

  const downloadPdf = async () => {
    setDownloadingPdf(true);
    try {
      const blob = await api.downloadReadinessPdf();
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'careervision_readiness_report.pdf';
      a.click();
      URL.revokeObjectURL(url);
    } finally {
      setDownloadingPdf(false);
    }
  };

  const downloadJson = () => {
    const blob = new Blob([JSON.stringify(analytics, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'careervision_performance_report.json';
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <span className="text-xs font-bold uppercase tracking-wider text-indigo-600">Module 08</span>
          <h2 className="text-2xl font-bold text-slate-900">Unified Performance Analytics</h2>
          <p className="text-sm text-slate-500">
            Track your career readiness, verified skills, interview trends, coding accuracy, and export official reports.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            onClick={downloadPdf}
            disabled={downloadingPdf}
            className="px-4 py-2 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 text-white text-xs font-semibold inline-flex items-center gap-1.5"
          >
            <FileText className="w-4 h-4" />
            {downloadingPdf ? 'Generating PDF...' : 'Download PDF Readiness Report'}
          </button>
          <button
            onClick={downloadJson}
            className="px-4 py-2 rounded-full bg-[var(--cv-input-bg)] hover:bg-[var(--cv-soft)] border border-[var(--cv-border)] text-[var(--cv-ink)] text-xs font-semibold inline-flex items-center gap-1.5 transition shadow-xs"
          >
            <Download className="w-4 h-4" /> Export JSON
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {cards.map((c) => (
          <div key={c.title} className="bg-white rounded-2xl border border-slate-200 p-5 shadow-xs flex flex-col justify-between">
            <div>
              <div className="text-xs font-bold uppercase tracking-wider text-slate-500">{c.title}</div>
              <div className={`text-3xl font-bold mt-2 ${c.accent}`}>{c.value}</div>
              <div className="text-xs font-semibold text-slate-700 mt-1">{c.sub}</div>
            </div>
            <p className="text-[11px] text-slate-500 mt-3 pt-2.5 border-t border-slate-100">{c.note}</p>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-xs">
          <div className="flex items-center gap-2 mb-4">
            <BarChart3 className="w-5 h-5 text-[var(--cv-accent)]" />
            <h3 className="font-bold text-[var(--cv-ink)]">Separated Competency Profile</h3>
          </div>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke={isDark ? 'rgba(196,181,253,0.14)' : 'rgba(99,68,245,0.10)'} />
                <XAxis dataKey="metric" tick={{ fontSize: 12, fill: isDark ? '#B6B1D4' : '#5F5D75' }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: isDark ? '#B6B1D4' : '#5F5D75' }} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: isDark ? 'rgba(22,19,44,0.96)' : 'rgba(255,255,255,0.96)',
                    borderColor: isDark ? 'rgba(196,181,253,0.24)' : 'rgba(99,68,245,0.18)',
                    borderRadius: '16px',
                    color: isDark ? '#F5F3FF' : '#17152B',
                  }}
                />
                <Bar dataKey="score" fill={isDark ? '#8B6EFF' : '#6344F5'} radius={[8, 8, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-xs">
          <div className="flex items-center gap-2 mb-4">
            <TrendingUp className="w-5 h-5 text-[var(--cv-accent)]" />
            <h3 className="font-bold text-[var(--cv-ink)]">Interview &amp; DSA Progress Over Time</h3>
          </div>
          {trends.interview_trend?.length > 0 || trends.coding_trend?.length > 0 ? (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart
                  data={
                    trends.interview_trend.length >= trends.coding_trend.length
                      ? trends.interview_trend
                      : trends.coding_trend
                  }
                >
                  <CartesianGrid strokeDasharray="3 3" stroke={isDark ? 'rgba(196,181,253,0.14)' : 'rgba(99,68,245,0.10)'} />
                  <XAxis dataKey="attempt" tick={{ fontSize: 11, fill: isDark ? '#B6B1D4' : '#5F5D75' }} />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: isDark ? '#B6B1D4' : '#5F5D75' }} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: isDark ? 'rgba(22,19,44,0.96)' : 'rgba(255,255,255,0.96)',
                      borderColor: isDark ? 'rgba(196,181,253,0.24)' : 'rgba(99,68,245,0.18)',
                      borderRadius: '16px',
                      color: isDark ? '#F5F3FF' : '#17152B',
                    }}
                  />
                  {trends.interview_trend.length > 0 && (
                    <Line type="monotone" dataKey="score" name="Interview Score" stroke={isDark ? '#8B6EFF' : '#6344F5'} strokeWidth={2.5} />
                  )}
                  {trends.coding_trend.length > 0 && (
                    <Line type="monotone" dataKey="pass_rate" name="DSA Pass %" stroke="#14B8A6" strokeWidth={2.5} />
                  )}
                </LineChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="h-64 flex items-center justify-center text-xs text-slate-400">
              Complete 1+ interviews or DSA submissions to see score progression over time.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
