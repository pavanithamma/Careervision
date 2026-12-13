import { useEffect, useState } from 'react';
import { BarChart3, Download } from 'lucide-react';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { api } from '../api';

export default function AnalyticsPage() {
  const [analytics, setAnalytics] = useState(null);

  useEffect(() => {
    api.getAnalytics().then(setAnalytics);
  }, []);

  if (!analytics) {
    return <div className="text-sm text-slate-500">Loading performance analytics...</div>;
  }

  const sc = analytics.scorecards;

  const cards = [
    {
      title: 'Career Alignment',
      value: `${sc.career_alignment.score}%`,
      sub: sc.career_alignment.label,
      note: sc.career_alignment.note,
      accent: 'text-blue-600',
    },
    {
      title: 'Skill Proficiency (Verified Ratio)',
      value: `${sc.skill_proficiency.score}%`,
      sub: `${sc.skill_proficiency.demonstrated_count} demonstrated / ${sc.skill_proficiency.claimed_count} claimed`,
      note: sc.skill_proficiency.note,
      accent: 'text-emerald-600',
    },
    {
      title: 'Interview Score',
      value: sc.interview_score.score !== null ? `${sc.interview_score.score}/100` : '—',
      sub: `${sc.interview_score.sessions_count} evaluated session(s)`,
      note: sc.interview_score.note,
      accent: 'text-indigo-600',
    },
    {
      title: 'DSA Coding Score',
      value: sc.coding_score.score !== null ? `${sc.coding_score.score}%` : '—',
      sub: `${sc.coding_score.problems_solved} problem(s) solved (${sc.coding_score.submissions_count} runs)`,
      note: sc.coding_score.note,
      accent: 'text-violet-600',
    },
    {
      title: 'Communication Feedback',
      value: sc.communication_feedback.score !== null ? `${sc.communication_feedback.score}/100` : '—',
      sub: 'Clarity & structure average',
      note: sc.communication_feedback.note,
      accent: 'text-sky-600',
    },
    {
      title: 'Session Integrity (Review Events)',
      value: `${sc.session_integrity.review_events} flag(s)`,
      sub: `${sc.session_integrity.total_events} total logged event(s)`,
      note: sc.session_integrity.note,
      accent: 'text-amber-600',
    },
  ];

  const chartData = [
    { metric: 'Career Fit', score: sc.career_alignment.score || 0 },
    { metric: 'Skill Verified', score: sc.skill_proficiency.score || 0 },
    { metric: 'Interview', score: sc.interview_score.score || 0 },
    { metric: 'DSA Coding', score: sc.coding_score.score || 0 },
    { metric: 'Communication', score: sc.communication_feedback.score || 0 },
  ];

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
            Track your career readiness, verified skills, interview performance, coding accuracy, and session integrity in one place.
          </p>
        </div>
        <button
          onClick={downloadJson}
          className="px-4 py-2 rounded-xl bg-slate-900 text-white text-xs font-semibold inline-flex items-center gap-1.5"
        >
          <Download className="w-4 h-4" /> Export Performance Report (JSON)
        </button>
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

      <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-xs">
        <div className="flex items-center gap-2 mb-4">
          <BarChart3 className="w-5 h-5 text-indigo-600" />
          <h3 className="font-bold text-slate-900">Separated Competency Profile</h3>
        </div>
        <div className="h-64">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis dataKey="metric" tick={{ fontSize: 12 }} />
              <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
              <Tooltip />
              <Bar dataKey="score" fill="#4f46e5" radius={[8, 8, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
}
