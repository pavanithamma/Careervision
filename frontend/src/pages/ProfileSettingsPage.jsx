import { useState } from 'react';
import { Award, CheckCircle2, FileText, GraduationCap, Settings as SettingsIcon, Sparkles, UserCheck } from 'lucide-react';
import { api } from '../api';
import { GlassCard, GlassPanel, PrimaryButton, SecondaryButton, SectionHeader } from '../components/ui/GlassUI';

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

export default function ProfileSettingsPage({ data, onRefresh, onNavigate, mode = 'profile' }) {
  const { user, profile, latest_resume, skill_ledger, roles } = data;
  const [form, setForm] = useState({
    full_name: profile?.full_name || user?.full_name || '',
    degree: profile?.degree || '',
    graduation_year: profile?.graduation_year || '',
    interests: profile?.interests || [],
    target_role: profile?.target_role || roles?.[0]?.title || '',
  });
  const [saving, setSaving] = useState(false);
  const [statusMsg, setStatusMsg] = useState('');
  const [errorMsg, setErrorMsg] = useState('');

  const completionSteps = [
    { label: 'Full Name & Education Details', done: Boolean(profile?.full_name && profile?.degree) },
    { label: 'Target Career & Interests Selected', done: Boolean(profile?.target_role && (profile?.interests?.length || 0) > 0) },
    { label: 'Resume Uploaded or Onboarding Completed', done: Boolean(latest_resume || profile?.onboarding_completed) },
    { label: 'CS Work-Style Profiler Completed', done: Boolean(profile?.riasec && Object.keys(profile.riasec).length > 0) },
    { label: 'At Least One Skill Verified (Demonstrated)', done: (skill_ledger || []).some((s) => s.status === 'Demonstrated') },
  ];
  const completedCount = completionSteps.filter((s) => s.done).length;
  const completionPct = Math.round((completedCount / completionSteps.length) * 100);

  const demonstratedSkills = (skill_ledger || []).filter((s) => s.status === 'Demonstrated');
  const claimedSkills = (skill_ledger || []).filter((s) => s.status !== 'Demonstrated');
  const fullName = profile?.full_name || user?.full_name || 'Student';
  const initials =
    fullName
      .split(/\s+/)
      .slice(0, 2)
      .map((p) => p[0]?.toUpperCase() || '')
      .join('') || 'CV';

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
    setStatusMsg('');
    setErrorMsg('');
    try {
      await api.updateProfile(form);
      setStatusMsg('Profile and career preferences saved.');
      await onRefresh();
    } catch (err) {
      setErrorMsg(err.message || 'Unable to save profile.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      <GlassPanel className="p-6 flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div className="flex items-center gap-4">
          <div className="h-14 w-14 rounded-2xl bg-gradient-to-br from-[#3A004D] to-[#8B4F67] text-[#F2EAEF] text-lg font-bold flex items-center justify-center shrink-0">
            {initials}
          </div>
          <SectionHeader
            eyebrow={mode === 'settings' ? 'Workspace Preferences' : 'Student Profile'}
            title={mode === 'settings' ? 'Account & Career Settings' : fullName}
            subtitle={
              mode === 'settings'
                ? 'Manage your target career alignment, preferences, and account verification.'
                : 'Academic credentials, verified technical skills, career interests, and readiness completeness.'
            }
          />
        </div>

        <GlassCard className="px-5 py-3.5 min-w-[235px]">
          <div className="flex items-center justify-between text-xs font-semibold text-[var(--cv-ink)]">
            <span>Profile Completion</span>
            <span className="font-bold text-[var(--cv-accent)] dark:text-[#D6BCCF]">{completionPct}%</span>
          </div>
          <div className="mt-2 h-2 w-full rounded-full bg-[var(--cv-soft)] overflow-hidden">
            <div
              className="h-full rounded-full bg-gradient-to-r from-[#8B4F67] to-[#9E7398] transition-all duration-500"
              style={{ width: `${completionPct}%` }}
            />
          </div>
          <div className="text-[11px] text-[var(--cv-muted)] mt-1.5 font-medium">
            {completedCount} of {completionSteps.length} milestones completed
          </div>
        </GlassCard>
      </GlassPanel>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <form onSubmit={handleSave} className="lg:col-span-7 glass-card p-6 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-base font-bold text-[var(--cv-ink)] flex items-center gap-2">
              {mode === 'settings' ? (
                <SettingsIcon className="w-4 h-4 text-[#8B4F67] dark:text-[#D6BCCF]" />
              ) : (
                <GraduationCap className="w-4 h-4 text-[#8B4F67] dark:text-[#D6BCCF]" />
              )}
              Student Information &amp; Education
            </h3>
            {statusMsg && <span className="text-xs font-semibold text-[var(--cv-ink)]">{statusMsg}</span>}
            {errorMsg && <span className="text-xs font-semibold text-[#8B4F67] dark:text-[#D6BCCF]">{errorMsg}</span>}
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
            <div>
              <label className="block text-xs font-semibold text-[var(--cv-ink)] mb-1" htmlFor="prof-name">
                Full Name
              </label>
              <input
                id="prof-name"
                value={form.full_name}
                onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                className="w-full rounded-xl border border-[var(--cv-border)] px-3.5 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-[var(--cv-ink)] mb-1" htmlFor="prof-email">
                Account Email
              </label>
              <input
                id="prof-email"
                value={user?.email || ''}
                disabled
                className="w-full rounded-xl border border-[var(--cv-border)] px-3.5 py-2 text-sm opacity-75 cursor-not-allowed"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3.5">
            <div className="sm:col-span-2">
              <label className="block text-xs font-semibold text-[var(--cv-ink)] mb-1" htmlFor="prof-degree">
                Degree / Academic Program
              </label>
              <input
                id="prof-degree"
                value={form.degree}
                onChange={(e) => setForm({ ...form, degree: e.target.value })}
                className="w-full rounded-xl border border-[var(--cv-border)] px-3.5 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-[var(--cv-ink)] mb-1" htmlFor="prof-grad">
                Graduation Year
              </label>
              <input
                id="prof-grad"
                value={form.graduation_year}
                onChange={(e) => setForm({ ...form, graduation_year: e.target.value })}
                className="w-full rounded-xl border border-[var(--cv-border)] px-3.5 py-2 text-sm"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-[var(--cv-ink)] mb-1" htmlFor="prof-role">
              Target Career Role
            </label>
            <select
              id="prof-role"
              value={form.target_role}
              onChange={(e) => setForm({ ...form, target_role: e.target.value })}
              className="w-full rounded-xl border border-[var(--cv-border)] px-3.5 py-2 text-sm"
            >
              {(roles || []).map((r) => (
                <option key={r.id} value={r.title}>
                  {r.title}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold text-[var(--cv-ink)] mb-2">Career Interests</label>
            <div className="flex flex-wrap gap-1.5">
              {INTEREST_OPTIONS.map((tag) => {
                const selected = form.interests.includes(tag);
                return (
                  <button
                    type="button"
                    key={tag}
                    onClick={() => toggleInterest(tag)}
                    className={`px-3 py-1 rounded-full text-xs font-semibold border transition ${
                      selected
                        ? 'bg-[#8B4F67] text-[#F2EAEF] border-[#8B4F67]'
                        : 'bg-[var(--cv-subtle)] text-[var(--cv-muted)] border-[var(--cv-border)] hover:bg-[var(--cv-soft)] hover:text-[var(--cv-ink)]'
                    }`}
                  >
                    {tag}
                  </button>
                );
              })}
            </div>
          </div>

          <div className="pt-2 flex flex-wrap gap-2.5">
            <PrimaryButton type="submit" disabled={saving}>
              {saving ? 'Saving Changes...' : 'Save Profile & Preferences'}
            </PrimaryButton>
            <SecondaryButton type="button" onClick={() => onNavigate('resume')}>
              Update Resume
            </SecondaryButton>
          </div>
        </form>

        <div className="lg:col-span-5 space-y-6">
          <GlassCard className="p-6 space-y-3">
            <h3 className="text-base font-bold text-[var(--cv-ink)] flex items-center gap-2">
              <UserCheck className="w-4 h-4 text-[#8B4F67] dark:text-[#D6BCCF]" /> Onboarding &amp; Readiness Checklist
            </h3>
            <div className="space-y-2">
              {completionSteps.map((st) => (
                <div
                  key={st.label}
                  className={`p-3 rounded-xl border text-xs flex items-center justify-between gap-2 ${
                    st.done
                      ? 'bg-[var(--cv-soft)] border-[var(--cv-border)] text-[var(--cv-ink)]'
                      : 'bg-[var(--cv-subtle)] border-[var(--cv-border)] text-[var(--cv-muted)]'
                  }`}
                >
                  <span className="font-medium">{st.label}</span>
                  <CheckCircle2 className={`w-4 h-4 shrink-0 ${st.done ? 'text-[#8B4F67] dark:text-[#D6BCCF]' : 'opacity-35'}`} />
                </div>
              ))}
            </div>
            <div className="pt-2 border-t border-[var(--cv-border)] flex items-center justify-between text-xs text-[var(--cv-muted)]">
              <span className="inline-flex items-center gap-1.5 truncate">
                <FileText className="w-3.5 h-3.5 text-[#8B4F67] dark:text-[#D6BCCF] shrink-0" />
                {latest_resume ? latest_resume.filename : 'No resume uploaded'}
              </span>
              <span className="px-2.5 py-0.5 rounded-full bg-[var(--cv-soft)] text-[var(--cv-ink)] font-semibold shrink-0">
                {user?.is_verified ? 'Verified Account' : 'Verification Pending'}
              </span>
            </div>
          </GlassCard>

          <GlassCard className="p-6 space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-bold text-[var(--cv-ink)] flex items-center gap-2">
                <Award className="w-4 h-4 text-[#8B4F67] dark:text-[#D6BCCF]" /> Tracked Skills ({skill_ledger?.length || 0})
              </h3>
              <button
                type="button"
                onClick={() => onNavigate('skills')}
                className="text-xs font-semibold text-[var(--cv-accent)] dark:text-[#D6BCCF] hover:text-[var(--cv-ink)] inline-flex items-center gap-1"
              >
                <Sparkles className="w-3.5 h-3.5" /> Verify Skills
              </button>
            </div>
            <div className="flex flex-wrap gap-1.5 max-h-44 overflow-y-auto">
              {demonstratedSkills.map((s) => (
                <span
                  key={s.skill}
                  className="px-2.5 py-1 rounded-full text-xs font-semibold bg-[#8B4F67] text-[#F2EAEF]"
                >
                  {s.skill} ✓
                </span>
              ))}
              {claimedSkills.map((s) => (
                <span
                  key={s.skill}
                  className="px-2.5 py-1 rounded-full text-xs font-medium bg-[var(--cv-soft)] text-[var(--cv-ink)] border border-[var(--cv-border)]"
                >
                  {s.skill}
                </span>
              ))}
              {!(skill_ledger || []).length && (
                <p className="text-xs text-[var(--cv-muted)]">Upload a resume or complete a skill quiz to populate skills.</p>
              )}
            </div>
          </GlassCard>
        </div>
      </div>
    </div>
  );
}
