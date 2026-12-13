import { useState } from 'react';
import { ArrowRight, CheckCircle2, FileText, Sparkles, Target, UserCheck } from 'lucide-react';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { api } from '../api';

const INTEREST_OPTIONS = [
  'Machine Learning',
  'Artificial Intelligence',
  'Data Science',
  'Data Analytics',
  'Data Engineering',
  'Backend Engineering',
  'Web Development',
  'Full Stack',
  'Frontend',
  'Cloud Computing',
  'DevOps',
  'Cybersecurity',
  'NLP',
];

export default function DashboardPage({ data, onRefresh, onNavigate }) {
  const { profile, latest_resume, skill_ledger, recommendations, target_gap, recent_activity, roles } = data;

  const [form, setForm] = useState({
    full_name: profile?.full_name || '',
    degree: profile?.degree || '',
    graduation_year: profile?.graduation_year || '',
    interests: profile?.interests || [],
    target_role: profile?.target_role || roles?.[0]?.title || '',
  });
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState('');

  const topRec = recommendations?.[0];
  const demonstratedCount = skill_ledger?.filter((s) => s.status === 'Demonstrated').length || 0;
  const claimedCount = skill_ledger?.filter((s) => s.status === 'Claimed').length || 0;

  const toggleInterest = (tag) => {
    setForm((prev) => ({
      ...prev,
      interests: prev.interests.includes(tag)
        ? prev.interests.filter((t) => t !== tag)
        : [...prev.interests, tag],
    }));
  };

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    setMsg('');
    try {
      await api.updateProfile(form);
      setMsg('Profile updated successfully.');
      await onRefresh();
    } catch (err) {
      setMsg(err.message);
    } finally {
      setSaving(false);
    }
  };

  const chartData = (recommendations || []).map((r) => ({
    name: r.title.replace(' Engineer', '').replace(' Developer', ''),
    score: r.match_score,
  }));

  return (
    <div className="space-y-6">
      <div className="rounded-2xl bg-gradient-to-r from-blue-900 via-indigo-700 to-violet-700 p-7 text-white shadow-lg">
        <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
          <div>
            <div className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider bg-white/15 px-3 py-1 rounded-full mb-3">
              <Sparkles className="w-3.5 h-3.5" /> Unified CareerVision Platform
            </div>
            <h2 className="text-2xl font-bold tracking-tight">Welcome back, {profile?.full_name || 'Student'}</h2>
            <p className="text-indigo-100 text-sm mt-1 max-w-2xl">
              Track resume evidence, verify technical skills, practice adaptive AI interviews, and solve DSA challenges in one integrated workspace.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              onClick={() => onNavigate('career')}
              className="px-4 py-2 rounded-xl bg-white text-indigo-700 text-sm font-semibold hover:bg-indigo-50 transition"
            >
              Upload Resume
            </button>
            <button
              onClick={() => onNavigate('combined')}
              className="px-4 py-2 rounded-xl bg-indigo-500/40 border border-white/25 text-white text-sm font-semibold hover:bg-indigo-500/60 transition"
            >
              Start Combined Interview
            </button>
          </div>
        </div>
      </div>

      {/* KPI Row */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-xs">
          <div className="flex items-center justify-between text-xs font-semibold uppercase tracking-wider text-slate-500">
            <span>Tracked Skills</span>
            <CheckCircle2 className="w-4 h-4 text-emerald-600" />
          </div>
          <div className="text-3xl font-bold text-slate-900 mt-2">{skill_ledger?.length || 0}</div>
          <div className="text-xs text-slate-500 mt-1">
            {demonstratedCount} demonstrated • {claimedCount} claimed
          </div>
        </div>

        <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-xs">
          <div className="flex items-center justify-between text-xs font-semibold uppercase tracking-wider text-slate-500">
            <span>Top Career Match</span>
            <Target className="w-4 h-4 text-indigo-600" />
          </div>
          <div className="text-3xl font-bold text-slate-900 mt-2">
            {skill_ledger?.length ? `${topRec?.match_score || 0}%` : '—'}
          </div>
          <div className="text-xs text-indigo-600 font-medium mt-1 truncate">
            {skill_ledger?.length ? topRec?.title : 'Upload resume to score'}
          </div>
        </div>

        <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-xs">
          <div className="flex items-center justify-between text-xs font-semibold uppercase tracking-wider text-slate-500">
            <span>Target Readiness</span>
            <UserCheck className="w-4 h-4 text-violet-600" />
          </div>
          <div className="text-3xl font-bold text-slate-900 mt-2">{target_gap?.match_percentage || 0}%</div>
          <div className="text-xs text-slate-500 mt-1 truncate">{target_gap?.role_title}</div>
        </div>

        <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-xs">
          <div className="flex items-center justify-between text-xs font-semibold uppercase tracking-wider text-slate-500">
            <span>Resume Status</span>
            <FileText className="w-4 h-4 text-blue-600" />
          </div>
          <div className="text-lg font-bold text-slate-900 mt-2 truncate">
            {latest_resume ? latest_resume.filename : 'Not Uploaded'}
          </div>
          <div className="text-xs text-slate-500 mt-1">
            {latest_resume ? `${latest_resume.word_count} words parsed` : 'PDF or DOCX supported'}
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Profile Form */}
        <form onSubmit={handleSave} className="lg:col-span-6 bg-white rounded-2xl border border-slate-200 p-6 shadow-xs space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-base font-bold text-slate-900">Student Profile & Target Role</h3>
            {msg && <span className="text-xs font-medium text-emerald-600">{msg}</span>}
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Full Name</label>
              <input
                value={form.full_name}
                onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Graduation Year</label>
              <input
                value={form.graduation_year}
                onChange={(e) => setForm({ ...form, graduation_year: e.target.value })}
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Degree / Program</label>
              <input
                value={form.degree}
                onChange={(e) => setForm({ ...form, degree: e.target.value })}
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Target Career Role</label>
              <select
                value={form.target_role}
                onChange={(e) => setForm({ ...form, target_role: e.target.value })}
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
              >
                {(roles || []).map((r) => (
                  <option key={r.id} value={r.title}>
                    {r.title}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-2">Career Interests</label>
            <div className="flex flex-wrap gap-1.5">
              {INTEREST_OPTIONS.map((tag) => {
                const selected = form.interests.includes(tag);
                return (
                  <button
                    type="button"
                    key={tag}
                    onClick={() => toggleInterest(tag)}
                    className={`px-2.5 py-1 rounded-full text-xs font-medium border transition ${
                      selected
                        ? 'bg-indigo-600 text-white border-indigo-600'
                        : 'bg-slate-50 text-slate-600 border-slate-200 hover:bg-slate-100'
                    }`}
                  >
                    {tag}
                  </button>
                );
              })}
            </div>
          </div>

          <button
            type="submit"
            disabled={saving}
            className="px-5 py-2.5 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 text-white text-sm font-semibold hover:opacity-95 transition disabled:opacity-60"
          >
            {saving ? 'Saving...' : 'Save Student Profile'}
          </button>
        </form>

        {/* Chart + Recent Activity */}
        <div className="lg:col-span-6 space-y-6">
          <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-xs">
            <div className="flex items-center justify-between mb-3">
              <h3 className="text-base font-bold text-slate-900">Top Career Compatibility</h3>
              <button
                onClick={() => onNavigate('career')}
                className="inline-flex items-center gap-1 text-xs font-semibold text-indigo-600 hover:text-indigo-800"
              >
                Explore Explainability <ArrowRight className="w-3.5 h-3.5" />
              </button>
            </div>
            {skill_ledger?.length ? (
              <div className="h-52">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={chartData} layout="vertical" margin={{ left: 10, right: 20 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis type="number" domain={[0, 100]} tick={{ fontSize: 11 }} />
                    <YAxis dataKey="name" type="category" width={120} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="score" fill="#4f46e5" radius={[0, 6, 6, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <div className="py-10 text-center text-sm text-slate-500">
                Upload a resume or complete a skill quiz to generate career compatibility scores.
              </div>
            )}
          </div>

          <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-xs">
            <h3 className="text-base font-bold text-slate-900 mb-3">Recent Platform Activity</h3>
            <div className="space-y-2.5 max-h-48 overflow-y-auto pr-1">
              {(recent_activity || []).length ? (
                recent_activity.map((act, idx) => (
                  <div key={idx} className="flex items-start justify-between gap-3 text-xs border-b border-slate-100 pb-2 last:border-0">
                    <div>
                      <span className="font-semibold text-slate-800">{act.action}</span>
                      <span className="text-slate-500"> — {act.details}</span>
                    </div>
                    <span className="text-slate-400 shrink-0">{act.created_at?.slice(11, 19)}</span>
                  </div>
                ))
              ) : (
                <p className="text-xs text-slate-500">No activity recorded yet.</p>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
