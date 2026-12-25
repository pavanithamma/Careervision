import { useEffect, useState } from 'react';
import {
  ArrowRight,
  BookOpen,
  Bot,
  Briefcase,
  CheckCircle2,
  FileText,
  Target,
  TrendingUp,
} from 'lucide-react';
import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { api } from '../api';
import { useTheme } from '../context/ThemeContext';
import {
  EmptyState,
  GlassCard,
  GlassPanel,
  PrimaryButton,
  ProgressCard,
  RecommendationCard,
  SecondaryButton,
  StatCard,
} from '../components/ui/GlassUI';

function computeResumeScore(latestResume, targetGap) {
  if (!latestResume) return null;
  const ex = latestResume.extracted || {};
  const sections = [
    (ex.skills || []).length >= 3 ? 25 : (ex.skills || []).length * 6,
    (ex.education || []).length > 0 ? 15 : 0,
    (ex.projects || []).length > 0 ? 15 : 0,
    (ex.experience || []).length > 0 ? 15 : 0,
    (ex.certifications || []).length > 0 ? 10 : 0,
  ];
  const structurePts = sections.reduce((a, b) => a + b, 0);
  const roleFitPts = targetGap?.match_percentage ? Math.round((targetGap.match_percentage / 100) * 20) : 0;
  return Math.min(100, structurePts + roleFitPts);
}

export default function DashboardPage({ data, onNavigate }) {
  const { isDark } = useTheme();
  const { profile, latest_resume, skill_ledger, recommendations, target_gap, recent_activity } = data;
  const [analytics, setAnalytics] = useState(null);

  useEffect(() => {
    api
      .getAnalytics()
      .then(setAnalytics)
      .catch(() => {});
  }, []);

  const topRec = recommendations?.[0];
  const totalSkills = skill_ledger?.length || 0;
  const demonstratedCount = skill_ledger?.filter((s) => s.status === 'Demonstrated').length || 0;
  const claimedCount = skill_ledger?.filter((s) => s.status === 'Claimed').length || 0;
  const skillProgressPct = totalSkills > 0 ? Math.round((demonstratedCount / totalSkills) * 100) : 0;

  const readinessScore = target_gap?.match_percentage ?? (topRec?.match_score || 0);
  const resumeScore = computeResumeScore(latest_resume, target_gap);
  const interviewCard = analytics?.scorecards?.interview_score;
  const interviewTrend = analytics?.trends?.interview_trend || [];
  const upcomingGoals = (target_gap?.prioritized_gaps || []).slice(0, 4);

  const careerChartData = (recommendations || []).map((r) => ({
    name: r.title.replace(' Engineer', '').replace(' Developer', ''),
    score: r.match_score,
  }));

  const gridStroke = isDark ? 'rgba(196, 181, 253, 0.14)' : 'rgba(99, 68, 245, 0.10)';
  const tickFill = isDark ? '#B6B1D4' : '#5F5D75';
  const yAxisFill = isDark ? '#F5F3FF' : '#17152B';
  const barFill = isDark ? '#8B6EFF' : '#6344F5';
  const tooltipStyle = {
    backgroundColor: isDark ? 'rgba(22, 19, 44, 0.96)' : 'rgba(255, 255, 255, 0.96)',
    borderColor: isDark ? 'rgba(196, 181, 253, 0.24)' : 'rgba(99, 68, 245, 0.18)',
    borderRadius: '16px',
    color: isDark ? '#F5F3FF' : '#17152B',
    boxShadow: '0 12px 28px -10px rgba(99, 68, 245, 0.22)',
  };

  return (
    <div className="space-y-6">
      {/* Iridescent Glass Welcome Banner */}
      <GlassCard className="p-6 sm:p-7 cv-stagger-1">
        <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-5">
          <div className="space-y-2 max-w-2xl">
            <span className="inline-flex items-center px-3 py-1 rounded-full bg-[var(--cv-soft)] border border-[var(--cv-border)] text-[var(--cv-accent)] text-xs font-semibold">
              Student Career Development
            </span>
            <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-[var(--cv-ink)]">
              Welcome back, <span className="font-serif-display italic font-normal text-[var(--cv-accent)] text-[1.12em]">{profile?.full_name || 'Student'}</span>
            </h1>
            <p className="text-sm text-[var(--cv-muted)] leading-relaxed">
              Steady, evidence-based preparation builds lasting career readiness. Review your alignment for{' '}
              <span className="font-semibold text-[var(--cv-ink)]">{profile?.target_role || 'your CS career path'}</span>, verify
              skills, and practice adaptive interviews.
            </p>
            <div className="flex flex-wrap gap-2.5 pt-2">
              <PrimaryButton onClick={() => onNavigate('resume')}>
                <FileText className="w-4 h-4" /> Analyze Resume
              </PrimaryButton>
              <SecondaryButton onClick={() => onNavigate('interview')}>
                <Bot className="w-4 h-4" /> Start AI Interview
              </SecondaryButton>
            </div>
          </div>

          <GlassPanel className="p-5 min-w-[240px] space-y-2.5">
            <div className="flex items-center justify-between text-xs font-semibold text-[var(--cv-ink)]">
              <span>Career Development Progress</span>
              <span className="text-[var(--cv-accent)] font-bold">{readinessScore}%</span>
            </div>
            <div className="h-2.5 w-full rounded-full bg-[var(--cv-soft)] overflow-hidden">
              <div
                className="h-full rounded-full bg-gradient-to-r from-[#6344F5] to-[#8B5CF6] transition-all duration-700"
                style={{ width: `${Math.min(100, readinessScore)}%` }}
              />
            </div>
            <div className="text-xs text-[var(--cv-muted)]">
              {target_gap
                ? `${target_gap.core_match_count} of ${target_gap.core_total_count} core skills matched`
                : 'Select a target role in My Profile'}
            </div>
          </GlassPanel>
        </div>
      </GlassCard>

      {/* 4 Summary Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 cv-stagger-2">
        <ProgressCard
          label="Career Readiness Score"
          value={totalSkills ? `${readinessScore}%` : '—'}
          percentage={readinessScore}
          icon={Target}
          description={target_gap?.role_title || topRec?.title || 'Upload resume to score'}
        />

        <ProgressCard
          label="Resume Score"
          value={resumeScore !== null ? `${resumeScore}/100` : 'Not Uploaded'}
          percentage={resumeScore || 0}
          icon={FileText}
          description={
            latest_resume ? `${latest_resume.filename} (${latest_resume.word_count} words)` : 'PDF or DOCX supported'
          }
        />

        <StatCard
          label="Interview Performance"
          value={interviewCard && interviewCard.score !== null ? `${interviewCard.score}/100` : 'No Sessions'}
          icon={Bot}
          description={
            interviewCard ? `${interviewCard.sessions_count} evaluated session(s)` : 'Complete a practice interview'
          }
          actionLabel="Practice Interview"
          onAction={() => onNavigate('interview')}
        />

        <ProgressCard
          label="Skills Progress"
          value={`${demonstratedCount} / ${totalSkills}`}
          percentage={skillProgressPct}
          icon={CheckCircle2}
          description={`${demonstratedCount} verified • ${claimedCount} claimed`}
        />
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 cv-stagger-3">
        <GlassCard className="lg:col-span-7 p-6 space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="text-base font-bold text-[var(--cv-ink)] flex items-center gap-2">
                <Briefcase className="w-4 h-4 text-[var(--cv-accent)]" /> Career Progress Overview
              </h3>
              <p className="text-xs text-[var(--cv-muted)] mt-0.5">Role compatibility across your top CS matches</p>
            </div>
            <button
              type="button"
              onClick={() => onNavigate('career')}
              className="text-xs font-semibold text-[var(--cv-accent)] hover:opacity-80 inline-flex items-center gap-1"
            >
              Details <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>

          {totalSkills > 0 ? (
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={careerChartData} layout="vertical" margin={{ left: 10, right: 20 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke={gridStroke} />
                  <XAxis type="number" domain={[0, 100]} tick={{ fontSize: 11, fill: tickFill }} />
                  <YAxis dataKey="name" type="category" width={125} tick={{ fontSize: 11, fill: yAxisFill }} />
                  <Tooltip contentStyle={tooltipStyle} />
                  <Bar dataKey="score" fill={barFill} radius={[0, 6, 6, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <EmptyState
              icon={Briefcase}
              title="No career scores yet"
              description="Upload your resume or take a skill quiz to generate personalized career recommendations."
              action={<SecondaryButton onClick={() => onNavigate('resume')}>Upload Resume</SecondaryButton>}
            />
          )}
        </GlassCard>

        <GlassCard className="lg:col-span-5 p-6 space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="text-base font-bold text-[var(--cv-ink)] flex items-center gap-2">
                <TrendingUp className="w-4 h-4 text-[var(--cv-accent)]" /> Interview Performance
              </h3>
              <p className="text-xs text-[var(--cv-muted)] mt-0.5">Score progression across sessions</p>
            </div>
            <button
              type="button"
              onClick={() => onNavigate('analytics')}
              className="text-xs font-semibold text-[var(--cv-accent)] hover:opacity-80 inline-flex items-center gap-1"
            >
              Analytics <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>

          {interviewTrend.length > 0 ? (
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={interviewTrend}>
                  <CartesianGrid strokeDasharray="3 3" stroke={gridStroke} />
                  <XAxis dataKey="attempt" tick={{ fontSize: 11, fill: tickFill }} />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: tickFill }} />
                  <Tooltip contentStyle={tooltipStyle} />
                  <Line type="monotone" dataKey="score" name="Score" stroke={barFill} strokeWidth={2.5} dot={{ fill: barFill }} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <EmptyState
              icon={Bot}
              title="No evaluated interviews yet"
              description="Complete an AI Interview session to track your technical and communication score trend."
              action={<SecondaryButton onClick={() => onNavigate('interview')}>Start Session</SecondaryButton>}
            />
          )}
        </GlassCard>
      </div>

      {/* Bottom Grid: Recommendations, Learning Goals & Recent Activities */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 cv-stagger-4">
        <div className="lg:col-span-6 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-base font-bold text-[var(--cv-ink)]">Recommended Career Roles</h3>
            <button
              type="button"
              onClick={() => onNavigate('career')}
              className="text-xs font-semibold text-[var(--cv-accent)] hover:opacity-80"
            >
              View All Roles →
            </button>
          </div>
          {totalSkills > 0 && recommendations?.length ? (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
              {recommendations.slice(0, 4).map((rec, idx) => (
                <RecommendationCard
                  key={rec.id}
                  role={rec}
                  index={idx}
                  onSelect={() => onNavigate('career')}
                />
              ))}
            </div>
          ) : (
            <EmptyState
              icon={Target}
              title="Career roles awaiting skills"
              description="Add skills via Resume Analysis or Learning & Skills to see ranked role recommendations."
            />
          )}
        </div>

        <div className="lg:col-span-6 space-y-6">
          <GlassCard className="p-6 space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-bold text-[var(--cv-ink)] flex items-center gap-2">
                <BookOpen className="w-4 h-4 text-[var(--cv-accent)]" /> Upcoming Learning Goals
              </h3>
              <button
                type="button"
                onClick={() => onNavigate('skills')}
                className="text-xs font-semibold text-[var(--cv-accent)] hover:opacity-80"
              >
                Learning &amp; Skills →
              </button>
            </div>
            {upcomingGoals.length > 0 ? (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                {upcomingGoals.map((g) => (
                  <div
                    key={g.skill}
                    className="p-3 rounded-xl bg-[var(--cv-subtle)] border border-[var(--cv-border)] flex items-center justify-between gap-2"
                  >
                    <div className="min-w-0">
                      <div className="text-xs font-semibold text-[var(--cv-ink)] truncate">{g.skill}</div>
                      <div className="text-[11px] text-[var(--cv-muted)] truncate">{g.category}</div>
                    </div>
                    <span className="px-2 py-0.5 rounded-full bg-[var(--cv-soft)] text-[var(--cv-ink)] border border-[var(--cv-border)] text-[10px] font-semibold shrink-0">
                      {g.priority}
                    </span>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-xs text-[var(--cv-muted)]">
                Core requirements for your target role are satisfied. Explore advanced roadmap projects in Learning &amp; Skills.
              </p>
            )}
          </GlassCard>

          <GlassCard className="p-6 space-y-3">
            <h3 className="text-base font-bold text-[var(--cv-ink)]">Recent Activities</h3>
            <div className="space-y-2.5 max-h-48 overflow-y-auto pr-1">
              {(recent_activity || []).length ? (
                recent_activity.map((act, idx) => (
                  <div
                    key={idx}
                    className="flex items-start justify-between gap-3 text-xs border-b border-[var(--cv-border)] pb-2 last:border-0"
                  >
                    <div>
                      <span className="font-semibold text-[var(--cv-ink)]">{act.action}</span>
                      <span className="text-[var(--cv-muted)]"> — {act.details}</span>
                    </div>
                    <span className="text-[var(--cv-accent)] shrink-0 font-medium">{act.created_at?.slice(11, 19)}</span>
                  </div>
                ))
              ) : (
                <p className="text-xs text-[var(--cv-muted)]">No recent activity recorded yet.</p>
              )}
            </div>
          </GlassCard>
        </div>
      </div>
    </div>
  );
}
