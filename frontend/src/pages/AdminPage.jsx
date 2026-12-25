import { useEffect, useState } from 'react';
import {
  Activity,
  CheckCircle2,
  Code2,
  Database,
  Download,
  FilePlus2,
  HardDriveDownload,
  KeyRound,
  PlusCircle,
  Search,
  ShieldAlert,
  ShieldCheck,
  Users,
} from 'lucide-react';
import { api } from '../api';

export default function AdminPage({ activeTab = 'admin_overview', onNavigate }) {
  const [overview, setOverview] = useState(null);
  const [sysStatus, setSysStatus] = useState(null);
  const [backingUp, setBackingUp] = useState(false);
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  // Accounts filters & Admin Password Reset modal/row state
  const [userSearch, setUserSearch] = useState('');
  const [roleFilter, setRoleFilter] = useState('all');
  const [resetUser, setResetUser] = useState(null);
  const [resetPassword, setResetPassword] = useState('');
  const [resetting, setResetting] = useState(false);

  // Proctoring audit filters
  const [procSearch, setProcSearch] = useState('');
  const [procSeverity, setProcSeverity] = useState('all');

  // Quiz Bank Form
  const [quizForm, setQuizForm] = useState({
    skill: 'Python',
    question: '',
    opt0: '',
    opt1: '',
    opt2: '',
    opt3: '',
    answer_index: 0,
  });

  // DSA Problem Form
  const [dsaForm, setDsaForm] = useState({
    id: '',
    title: '',
    difficulty: 'Easy',
    category: 'Arrays',
    description: '',
    function_name: 'solve_problem',
    java_method: 'solveProblem',
    python_starter: 'def solve_problem(nums):\n    pass\n',
    java_starter: 'public class Solution {\n    public static int solveProblem(int[] nums) {\n        return 0;\n    }\n}\n',
    sample_args_json: '[[1, 2, 3]]',
    sample_expected_json: '6',
  });

  const loadAll = async () => {
    try {
      const [ov, sys] = await Promise.all([api.getAdminOverview(), api.getAdminSystem()]);
      setOverview(ov);
      setSysStatus(sys);
    } catch (e) {
      setErr(e.message || 'Failed to load admin console.');
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const handleCreateBackup = async () => {
    setBackingUp(true);
    setMsg('');
    setErr('');
    try {
      const res = await api.createAdminBackup();
      setSysStatus((prev) => (prev ? { ...prev, backups: res.backups } : prev));
      setMsg(`Backup snapshot created: ${res.backup.filename} (${Math.round(res.backup.size_bytes / 1024)} KB).`);
    } catch (e) {
      setErr(e.message || 'Backup failed.');
    } finally {
      setBackingUp(false);
    }
  };

  const handleDownloadBackup = async (filename) => {
    try {
      const blob = await api.downloadAdminBackup(filename);
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      a.click();
      URL.revokeObjectURL(url);
    } catch (e) {
      setErr(e.message || 'Download failed.');
    }
  };

  const handleResetPassword = async (e) => {
    e.preventDefault();
    if (!resetUser) return;
    setResetting(true);
    setMsg('');
    setErr('');
    try {
      const res = await api.resetAdminUserPassword(resetUser.id, resetPassword);
      setMsg(`Updated password for ${res.email} and revoked active sessions.`);
      setResetUser(null);
      setResetPassword('');
      await loadAll();
    } catch (e2) {
      setErr(e2.message || 'Failed to reset user password.');
    } finally {
      setResetting(false);
    }
  };

  const handleVerifyToggle = async (u) => {
    setMsg('');
    setErr('');
    try {
      await api.verifyAdminUser(u.id, !u.is_verified);
      setMsg(`${u.email} marked as ${!u.is_verified ? 'Verified' : 'Pending'}.`);
      await loadAll();
    } catch (e) {
      setErr(e.message || 'Failed to update verification state.');
    }
  };

  const handleAddQuiz = async (e) => {
    e.preventDefault();
    setMsg('');
    setErr('');
    try {
      const options = [quizForm.opt0, quizForm.opt1, quizForm.opt2, quizForm.opt3].filter((o) => o.trim());
      const res = await api.addAdminQuiz({
        skill: quizForm.skill,
        question: quizForm.question,
        options,
        answer_index: Number(quizForm.answer_index),
      });
      setQuizForm({ ...quizForm, question: '', opt0: '', opt1: '', opt2: '', opt3: '' });
      setMsg(`Added quiz question to ${res.skill} (${res.total_questions} total).`);
      await loadAll();
    } catch (e2) {
      setErr(e2.message || 'Failed to add quiz question.');
    }
  };

  const handleAddDsa = async (e) => {
    e.preventDefault();
    setMsg('');
    setErr('');
    try {
      const parsedArgs = JSON.parse(dsaForm.sample_args_json);
      const parsedExp = JSON.parse(dsaForm.sample_expected_json);
      const res = await api.addAdminDsaProblem({
        id: dsaForm.id.trim() || dsaForm.title.trim().toLowerCase().replace(/[^a-z0-9]+/g, '_'),
        title: dsaForm.title,
        difficulty: dsaForm.difficulty,
        category: dsaForm.category,
        description: dsaForm.description,
        function_name: dsaForm.function_name,
        java_method: dsaForm.java_method,
        python_starter: dsaForm.python_starter,
        java_starter: dsaForm.java_starter,
        sample_args: Array.isArray(parsedArgs) ? parsedArgs : [parsedArgs],
        sample_expected: parsedExp,
      });
      setDsaForm({ ...dsaForm, id: '', title: '', description: '' });
      setMsg(`Added DSA problem '${res.problem_id}' to the curated coding bank.`);
      await loadAll();
    } catch (e2) {
      setErr(e2.message || 'Invalid JSON arguments or failed to add DSA problem.');
    }
  };

  if (!overview) {
    if (err) {
      return <div className="p-4 rounded-xl bg-rose-50 border border-rose-200 text-sm text-rose-700">{err}</div>;
    }
    return <div className="text-sm text-slate-500">Loading Admin Console...</div>;
  }

  const filteredUsers = (overview.users || []).filter((u) => {
    if (roleFilter === 'student' && u.role !== 'student') return false;
    if (roleFilter === 'admin' && u.role !== 'admin') return false;
    if (roleFilter === 'pending' && u.is_verified) return false;
    if (userSearch.trim()) {
      const q = userSearch.trim().toLowerCase();
      return (
        u.full_name.toLowerCase().includes(q) ||
        u.email.toLowerCase().includes(q) ||
        (u.degree || '').toLowerCase().includes(q) ||
        (u.target_role || '').toLowerCase().includes(q)
      );
    }
    return true;
  });

  const filteredLogs = (overview.proctoring_logs || []).filter((ev) => {
    if (procSeverity !== 'all' && ev.severity !== procSeverity) return false;
    if (procSearch.trim()) {
      const q = procSearch.trim().toLowerCase();
      return (
        (ev.full_name || '').toLowerCase().includes(q) ||
        (ev.email || '').toLowerCase().includes(q) ||
        (ev.event_type || '').toLowerCase().includes(q) ||
        (ev.details || '').toLowerCase().includes(q)
      );
    }
    return true;
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-3">
        <div>
          <span className="text-xs font-bold uppercase tracking-wider text-indigo-600">
            Administration Portal · {activeTab.replace('admin_', '').toUpperCase()}
          </span>
          <h2 className="text-2xl font-bold text-slate-900">
            {activeTab === 'admin_overview' && 'Platform Overview & Telemetry'}
            {activeTab === 'admin_accounts' && 'Registered Accounts & Password Authority'}
            {activeTab === 'admin_database' && 'Database Inspector & Backups'}
            {activeTab === 'admin_banks' && 'Skill Quiz & DSA Question Banks'}
            {activeTab === 'admin_proctoring' && 'Cross-Student Proctoring Audit Logs'}
          </h2>
          <p className="text-sm text-slate-500">
            {activeTab === 'admin_overview' && 'Monitor live server latency, request volume, database status, and platform KPIs.'}
            {activeTab === 'admin_accounts' && 'Inspect student & admin accounts, verify emails, and reset student passwords securely.'}
            {activeTab === 'admin_database' && 'Inspect live table row counts and trigger or download consistent database backups.'}
            {activeTab === 'admin_banks' && 'Expand curated Skill Verification quizzes and LeetCode-style DSA challenges.'}
            {activeTab === 'admin_proctoring' && 'Review timestamped webcam, focus, fullscreen, and integrity flags across candidates.'}
          </p>
        </div>
      </div>

      {err && <div className="p-3.5 rounded-xl bg-rose-50 border border-rose-200 text-xs text-rose-700 font-semibold">{err}</div>}
      {msg && <div className="p-3.5 rounded-xl bg-emerald-50 border border-emerald-200 text-xs text-emerald-800 font-semibold">{msg}</div>}

      {/* MODULE A0: OVERVIEW & TELEMETRY */}
      {activeTab === 'admin_overview' && (
        <div className="space-y-6">
          <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
            {[
              { label: 'Registered Users', val: overview.counts.total_users },
              { label: 'Resumes Parsed', val: overview.counts.total_resumes },
              { label: 'Interviews Conducted', val: overview.counts.total_interviews },
              { label: 'DSA Submissions', val: overview.counts.total_submissions },
              { label: 'Proctoring Flags', val: overview.counts.proctoring_flags },
            ].map((k) => (
              <div key={k.label} className="bg-white rounded-2xl border border-slate-200 p-4 shadow-xs">
                <div className="text-[11px] font-bold uppercase text-slate-500">{k.label}</div>
                <div className="text-2xl font-bold text-indigo-700 mt-1">{k.val}</div>
              </div>
            ))}
          </div>

          {sysStatus && (
            <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-xs space-y-4">
              <h3 className="font-bold text-slate-900 flex items-center gap-2">
                <Activity className="w-5 h-5 text-indigo-600" /> Server Health &amp; Telemetry
              </h3>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
                <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200/70">
                  <div className="text-slate-500">Database Engine</div>
                  <div className="font-bold text-slate-800 uppercase mt-0.5">
                    {sysStatus.database?.backend} {sysStatus.database?.wal_enabled ? '(WAL)' : ''}
                  </div>
                </div>
                <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200/70">
                  <div className="text-slate-500">Coding Sandbox</div>
                  <div className="font-bold text-slate-800 mt-0.5 truncate" title={sysStatus.sandbox?.label}>
                    {sysStatus.sandbox?.label}
                  </div>
                </div>
                <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200/70">
                  <div className="text-slate-500">API Latency (p50 / p95)</div>
                  <div className="font-bold text-indigo-700 mt-0.5">
                    {sysStatus.p50_latency_ms} ms / {sysStatus.p95_latency_ms} ms
                  </div>
                </div>
                <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200/70">
                  <div className="text-slate-500">Uptime &amp; Reliability</div>
                  <div className="font-bold text-emerald-700 mt-0.5">
                    {sysStatus.uptime_sec}s · {sysStatus.total_requests} req · {sysStatus.error_5xx_count} 5xx
                  </div>
                </div>
              </div>
            </div>
          )}

          {onNavigate && (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              {[
                { id: 'admin_accounts', title: 'Manage Accounts', desc: 'View students & reset passwords', icon: Users },
                { id: 'admin_database', title: 'Database & Backups', desc: 'Row counts & pg_dump snapshots', icon: Database },
                { id: 'admin_banks', title: 'Question Banks', desc: 'Add Skill Quizzes & DSA Problems', icon: FilePlus2 },
                { id: 'admin_proctoring', title: 'Proctoring Audit', desc: 'Review candidate integrity logs', icon: ShieldAlert },
              ].map((card) => {
                const Icon = card.icon;
                return (
                  <button
                    key={card.id}
                    type="button"
                    onClick={() => onNavigate(card.id)}
                    className="text-left bg-white rounded-2xl border border-slate-200 p-5 shadow-xs hover:border-indigo-300 transition space-y-2"
                  >
                    <Icon className="w-5 h-5 text-indigo-600" />
                    <div className="font-bold text-slate-900 text-sm">{card.title}</div>
                    <div className="text-xs text-slate-500">{card.desc}</div>
                  </button>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* MODULE A1: REGISTERED ACCOUNTS & PASSWORD RESET AUTHORITY */}
      {activeTab === 'admin_accounts' && (
        <div className="space-y-5">
          <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-xs flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
            <div className="relative flex-1 max-w-md">
              <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
              <input
                type="text"
                value={userSearch}
                onChange={(e) => setUserSearch(e.target.value)}
                placeholder="Search by name, email, degree, or target role..."
                className="w-full rounded-xl border border-slate-200 pl-9 pr-3 py-2 text-xs"
              />
            </div>
            <div className="flex bg-slate-100 p-1 rounded-xl gap-1 text-xs">
              {[
                { id: 'all', label: 'All' },
                { id: 'student', label: 'Students' },
                { id: 'admin', label: 'Admins' },
                { id: 'pending', label: 'Pending Verify' },
              ].map((f) => (
                <button
                  key={f.id}
                  type="button"
                  onClick={() => setRoleFilter(f.id)}
                  className={`px-3 py-1 rounded-lg font-semibold transition ${
                    roleFilter === f.id ? 'bg-white text-indigo-700 shadow-xs' : 'text-slate-600'
                  }`}
                >
                  {f.label}
                </button>
              ))}
            </div>
          </div>

          {resetUser && (
            <form onSubmit={handleResetPassword} className="bg-white rounded-2xl border border-indigo-200 p-5 shadow-xs flex flex-col sm:flex-row sm:items-end gap-3">
              <div className="flex-1">
                <label className="block text-xs font-bold text-indigo-800 mb-1">
                  Set New Password for {resetUser.full_name} ({resetUser.email})
                </label>
                <input
                  type="password"
                  required
                  minLength={6}
                  value={resetPassword}
                  onChange={(e) => setResetPassword(e.target.value)}
                  placeholder="Enter new password (minimum 6 characters)"
                  className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
                />
              </div>
              <div className="flex gap-2">
                <button
                  type="submit"
                  disabled={resetting}
                  className="px-4 py-2 rounded-xl bg-indigo-600 text-white text-xs font-bold hover:bg-indigo-700 disabled:opacity-60"
                >
                  {resetting ? 'Updating...' : 'Update Password'}
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setResetUser(null);
                    setResetPassword('');
                  }}
                  className="px-4 py-2 rounded-xl border border-slate-200 text-xs font-semibold"
                >
                  Cancel
                </button>
              </div>
            </form>
          )}

          <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-xs space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="font-bold text-slate-900 flex items-center gap-2">
                <Users className="w-5 h-5 text-indigo-600" /> Registered Accounts ({filteredUsers.length})
              </h3>
            </div>
            <div className="overflow-x-auto max-h-[520px] overflow-y-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 text-slate-500 uppercase">
                  <tr>
                    <th className="py-2.5 px-3">ID / Name / Email</th>
                    <th className="py-2.5 px-3">Degree / Target</th>
                    <th className="py-2.5 px-3">Role</th>
                    <th className="py-2.5 px-3">Status</th>
                    <th className="py-2.5 px-3">Admin Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {filteredUsers.map((u) => (
                    <tr key={u.id}>
                      <td className="py-2.5 px-3">
                        <div className="font-semibold text-slate-800">
                          #{u.id} · {u.full_name}
                        </div>
                        <div className="text-[11px] text-slate-500">{u.email}</div>
                      </td>
                      <td className="py-2.5 px-3 text-slate-600">
                        <div>{u.role === 'admin' ? 'System Administrator' : u.target_role || 'Undecided Role'}</div>
                        <div className="text-[11px] text-slate-400">{u.degree || '—'}</div>
                      </td>
                      <td className="py-2.5 px-3">
                        <span
                          className={`px-2 py-0.5 rounded-full font-semibold uppercase text-[10px] ${
                            u.role === 'admin' ? 'bg-gradient-to-r from-[#6344F5] to-[#8B5CF6] text-white' : 'bg-[var(--cv-soft)] text-[var(--cv-ink)]'
                          }`}
                        >
                          {u.role}
                        </span>
                      </td>
                      <td className="py-2.5 px-3">
                        <span className={u.is_verified ? 'text-emerald-700 font-semibold' : 'text-amber-600 font-semibold'}>
                          {u.is_verified ? 'Verified' : 'Pending'}
                        </span>
                      </td>
                      <td className="py-2.5 px-3">
                        {u.role === 'student' ? (
                          <div className="flex flex-wrap gap-2">
                            <button
                              type="button"
                              onClick={() => {
                                setResetUser(u);
                                setResetPassword('');
                              }}
                              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-indigo-50 text-indigo-700 hover:bg-indigo-100 font-semibold"
                            >
                              <KeyRound className="w-3 h-3" /> Change Password
                            </button>
                            <button
                              type="button"
                              onClick={() => handleVerifyToggle(u)}
                              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-emerald-50 text-emerald-700 hover:bg-emerald-100 font-semibold"
                            >
                              <CheckCircle2 className="w-3 h-3" /> {u.is_verified ? 'Unverify' : 'Verify'}
                            </button>
                          </div>
                        ) : (
                          <span className="text-[11px] text-slate-400">Managed via .env</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* MODULE A2: DATABASE INSPECTOR & BACKUPS */}
      {activeTab === 'admin_database' && (
        <div className="space-y-6">
          <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-xs space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="font-bold text-slate-900 flex items-center gap-2">
                <Database className="w-5 h-5 text-indigo-600" /> Live Table Row Counts (
                {sysStatus?.database?.backend?.toUpperCase() || 'DB'})
              </h3>
              <span className="text-xs font-semibold px-2.5 py-1 rounded-full bg-indigo-50 text-indigo-700">
                {sysStatus?.database?.target}
              </span>
            </div>
            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-3 text-xs">
              {Object.entries(overview.table_counts || {}).map(([tbl, count]) => (
                <div key={tbl} className="p-3.5 rounded-xl bg-slate-50 border border-slate-200/70">
                  <div className="font-mono text-[11px] text-slate-500 truncate">{tbl}</div>
                  <div className="text-xl font-bold text-slate-900 mt-1">{count} rows</div>
                </div>
              ))}
            </div>
          </div>

          <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-xs space-y-4">
            <div className="flex items-center justify-between gap-2">
              <h3 className="font-bold text-slate-900 flex items-center gap-2">
                <HardDriveDownload className="w-5 h-5 text-emerald-600" /> Database Backups &amp; Recovery Snapshots
              </h3>
              <button
                type="button"
                onClick={handleCreateBackup}
                disabled={backingUp}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-emerald-600 text-white text-xs font-semibold hover:bg-emerald-700 disabled:opacity-60"
              >
                <HardDriveDownload className="w-3.5 h-3.5" />
                {backingUp ? 'Creating Snapshot...' : 'Create Backup Now'}
              </button>
            </div>
            <div className="max-h-72 overflow-y-auto divide-y divide-slate-100 text-xs">
              {(sysStatus?.backups || []).length ? (
                sysStatus.backups.map((b) => (
                  <div key={b.filename} className="py-2.5 flex items-center justify-between gap-2">
                    <div>
                      <div className="font-semibold text-slate-800">{b.filename}</div>
                      <div className="text-[11px] text-slate-500">
                        {Math.round(b.size_bytes / 1024)} KB · {b.modified_at?.slice(0, 19)} UTC
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={() => handleDownloadBackup(b.filename)}
                      className="inline-flex items-center gap-1 text-indigo-600 font-semibold hover:underline"
                    >
                      <Download className="w-3.5 h-3.5" /> Download
                    </button>
                  </div>
                ))
              ) : (
                <div className="py-8 text-center text-slate-400">
                  No backup snapshots yet. Click &quot;Create Backup Now&quot; to create a SQL/DB dump.
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* MODULE A3: QUESTION BANKS (SKILL QUIZZES + DSA PROBLEMS) */}
      {activeTab === 'admin_banks' && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-xs space-y-2">
              <div className="text-xs font-bold uppercase text-slate-500">Curated Skill Quiz Bank</div>
              <div className="flex flex-wrap gap-2">
                {Object.entries(overview.quiz_summary || {}).map(([sk, cnt]) => (
                  <span key={sk} className="px-2.5 py-1 rounded-full bg-indigo-50 text-indigo-700 text-xs font-semibold">
                    {sk}: {cnt} Qs
                  </span>
                ))}
              </div>
            </div>
            <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-xs space-y-2">
              <div className="text-xs font-bold uppercase text-slate-500">Curated DSA Coding Bank</div>
              <div className="flex flex-wrap gap-2 text-xs font-bold">
                <span className="px-3 py-1 rounded-full bg-slate-100 text-slate-800">
                  Total: {overview.dsa_summary?.total || 0}
                </span>
                <span className="px-3 py-1 rounded-full bg-emerald-50 text-emerald-700">
                  Easy: {overview.dsa_summary?.easy || 0}
                </span>
                <span className="px-3 py-1 rounded-full bg-amber-50 text-amber-700">
                  Medium: {overview.dsa_summary?.medium || 0}
                </span>
                <span className="px-3 py-1 rounded-full bg-rose-50 text-rose-700">
                  Hard: {overview.dsa_summary?.hard || 0}
                </span>
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            <form onSubmit={handleAddQuiz} className="lg:col-span-6 bg-white rounded-2xl border border-slate-200 p-6 shadow-xs space-y-3">
              <h3 className="font-bold text-slate-900 flex items-center gap-2">
                <PlusCircle className="w-5 h-5 text-emerald-600" /> Add Skill Quiz Question
              </h3>
              <div className="grid grid-cols-2 gap-3">
                <input
                  value={quizForm.skill}
                  onChange={(e) => setQuizForm({ ...quizForm, skill: e.target.value })}
                  placeholder="Skill (e.g., Python, SQL)"
                  required
                  className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
                />
                <select
                  value={quizForm.answer_index}
                  onChange={(e) => setQuizForm({ ...quizForm, answer_index: Number(e.target.value) })}
                  className="rounded-xl border border-slate-200 px-3 py-2 text-xs bg-white"
                >
                  <option value={0}>Correct: Option 1</option>
                  <option value={1}>Correct: Option 2</option>
                  <option value={2}>Correct: Option 3</option>
                  <option value={3}>Correct: Option 4</option>
                </select>
              </div>
              <input
                value={quizForm.question}
                onChange={(e) => setQuizForm({ ...quizForm, question: e.target.value })}
                placeholder="Question text..."
                required
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs"
              />
              <div className="grid grid-cols-2 gap-2">
                <input value={quizForm.opt0} onChange={(e) => setQuizForm({ ...quizForm, opt0: e.target.value })} placeholder="Option 1" required className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs" />
                <input value={quizForm.opt1} onChange={(e) => setQuizForm({ ...quizForm, opt1: e.target.value })} placeholder="Option 2" required className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs" />
                <input value={quizForm.opt2} onChange={(e) => setQuizForm({ ...quizForm, opt2: e.target.value })} placeholder="Option 3 (optional)" className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs" />
                <input value={quizForm.opt3} onChange={(e) => setQuizForm({ ...quizForm, opt3: e.target.value })} placeholder="Option 4 (optional)" className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs" />
              </div>
              <button type="submit" className="px-4 py-2 rounded-xl bg-emerald-600 text-white text-xs font-semibold">
                Save Quiz Question
              </button>
            </form>

            <form onSubmit={handleAddDsa} className="lg:col-span-6 bg-white rounded-2xl border border-slate-200 p-6 shadow-xs space-y-3">
              <h3 className="font-bold text-slate-900 flex items-center gap-2">
                <Code2 className="w-5 h-5 text-indigo-600" /> Add DSA Coding Problem
              </h3>
              <div className="grid grid-cols-2 gap-3">
                <input
                  value={dsaForm.title}
                  onChange={(e) => setDsaForm({ ...dsaForm, title: e.target.value })}
                  placeholder="Title (e.g., Array Sum)"
                  required
                  className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
                />
                <input
                  value={dsaForm.id}
                  onChange={(e) => setDsaForm({ ...dsaForm, id: e.target.value })}
                  placeholder="ID slug (optional)"
                  className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <select
                  value={dsaForm.difficulty}
                  onChange={(e) => setDsaForm({ ...dsaForm, difficulty: e.target.value })}
                  className="rounded-xl border border-slate-200 px-3 py-2 text-xs bg-white"
                >
                  <option value="Easy">Difficulty: Easy</option>
                  <option value="Medium">Difficulty: Medium</option>
                  <option value="Hard">Difficulty: Hard</option>
                </select>
                <input
                  value={dsaForm.category}
                  onChange={(e) => setDsaForm({ ...dsaForm, category: e.target.value })}
                  placeholder="Category (e.g., Arrays)"
                  required
                  className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
                />
              </div>
              <textarea
                rows={2}
                value={dsaForm.description}
                onChange={(e) => setDsaForm({ ...dsaForm, description: e.target.value })}
                placeholder="Problem statement..."
                required
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs"
              />
              <div className="grid grid-cols-2 gap-2">
                <input
                  value={dsaForm.sample_args_json}
                  onChange={(e) => setDsaForm({ ...dsaForm, sample_args_json: e.target.value })}
                  placeholder='Sample args JSON e.g. [[1,2,3]]'
                  required
                  className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-mono"
                />
                <input
                  value={dsaForm.sample_expected_json}
                  onChange={(e) => setDsaForm({ ...dsaForm, sample_expected_json: e.target.value })}
                  placeholder='Expected JSON e.g. 6'
                  required
                  className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-mono"
                />
              </div>
              <button type="submit" className="px-4 py-2 rounded-xl bg-indigo-600 text-white text-xs font-semibold">
                Save DSA Problem
              </button>
            </form>
          </div>
        </div>
      )}

      {/* MODULE A4: PROCTORING AUDIT */}
      {activeTab === 'admin_proctoring' && (
        <div className="space-y-4">
          <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-xs flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
            <div className="relative flex-1 max-w-md">
              <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
              <input
                type="text"
                value={procSearch}
                onChange={(e) => setProcSearch(e.target.value)}
                placeholder="Filter by student, email, or event type..."
                className="w-full rounded-xl border border-slate-200 pl-9 pr-3 py-2 text-xs"
              />
            </div>
            <div className="flex bg-slate-100 p-1 rounded-xl gap-1 text-xs">
              {['all', 'high', 'warning', 'info'].map((sev) => (
                <button
                  key={sev}
                  type="button"
                  onClick={() => setProcSeverity(sev)}
                  className={`px-3 py-1 rounded-lg font-semibold uppercase transition ${
                    procSeverity === sev ? 'bg-white text-indigo-700 shadow-xs' : 'text-slate-600'
                  }`}
                >
                  {sev}
                </button>
              ))}
            </div>
          </div>

          <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-xs space-y-3">
            <h3 className="font-bold text-slate-900 flex items-center gap-2">
              <ShieldAlert className="w-5 h-5 text-amber-500" /> Cross-Student Proctoring Audit ({filteredLogs.length})
            </h3>
            <div className="max-h-[520px] overflow-y-auto divide-y divide-slate-100 text-xs">
              {filteredLogs.length ? (
                filteredLogs.map((ev) => (
                  <div key={ev.id} className="py-2.5 flex items-start justify-between gap-3">
                    <div>
                      <span className="font-bold text-slate-800">{ev.full_name}</span>{' '}
                      <span className="text-slate-400 text-[11px]">({ev.email})</span>{' '}
                      <span
                        className={`px-1.5 py-0.5 rounded text-[10px] font-bold uppercase ${
                          ev.severity === 'high'
                            ? 'bg-rose-50 text-rose-700'
                            : ev.severity === 'warning'
                            ? 'bg-amber-50 text-amber-800'
                            : 'bg-slate-100 text-slate-600'
                        }`}
                      >
                        {ev.event_type}
                      </span>
                      <div className="text-slate-600 mt-0.5">{ev.details}</div>
                    </div>
                    <span className="text-slate-400 shrink-0">{ev.created_at?.slice(0, 19).replace('T', ' ')}</span>
                  </div>
                ))
              ) : (
                <div className="py-12 text-center text-slate-400 flex items-center justify-center gap-1.5">
                  <ShieldCheck className="w-4 h-4 text-emerald-500" /> No matching integrity events recorded.
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
