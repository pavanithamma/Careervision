import { useState } from 'react';
import { CheckCircle2, Layers, Maximize2, ShieldCheck } from 'lucide-react';
import { api } from '../api';
import CodingArenaPage from './CodingArenaPage';

export default function CombinedInterviewPage({ data, onRefresh, onLaunchExam }) {
  const { roles, profile } = data;
  const [roleId, setRoleId] = useState(
    roles?.find((r) => r.title === profile?.target_role)?.id || roles?.[0]?.id || 'backend_developer'
  );
  const [stage, setStage] = useState(0);
  const [session, setSession] = useState(null);
  const [answer, setAnswer] = useState('');
  const [error, setError] = useState('');
  const [codingSummary, setCodingSummary] = useState(null);
  const [proctorSummary, setProctorSummary] = useState(null);

  const launchFullscreenExam = async () => {
    if (!document.fullscreenElement && document.documentElement.requestFullscreen) {
      try {
        await document.documentElement.requestFullscreen();
        await navigator.keyboard?.lock?.(['Escape']).catch(() => {});
      } catch {
        // Fallback overlay in LiveExamShell prompts locked fullscreen
      }
    }
    const roleObj = (roles || []).find((r) => r.id === roleId) || roles?.[0];
    onLaunchExam({
      roleId: roleObj?.id || roleId,
      roleTitle: roleObj?.title || 'Technical Role',
      interviewType: 'Resume-Based',
      includeDsa: true,
      preflightStream: null,
    });
  };

  const beginInline = async () => {
    setError('');
    try {
      const res = await api.startInterview(roleId, 'Resume-Based', 'Assessment');
      setSession(res);
      setStage(1);
    } catch (err) {
      setError(err.message || 'Could not start interview.');
    }
  };

  const submitAnswer = async (e) => {
    e.preventDefault();
    if (!answer.trim() || !session) return;
    setError('');
    try {
      const res = await api.sendInterviewTurn(session.session_id, answer.trim());
      setSession({ ...session, ...res });
      setAnswer('');
      if (res.status === 'completed') {
        setStage(2);
      }
    } catch (err) {
      setError(err.message || 'Failed to submit answer.');
    }
  };

  const finishCombined = async () => {
    const proc = await api.getProctoringEvents();
    setProctorSummary(proc);
    await onRefresh();
    setStage(3);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <span className="text-xs font-bold uppercase tracking-wider text-indigo-600">Module 07</span>
          <h2 className="text-2xl font-bold text-slate-900">Combined Technical Interview</h2>
          <p className="text-sm text-slate-500">
            Integrated end-to-end technical assessment: Resume & Technical Q&A → Live DSA Coding Challenge → Unified Report.
          </p>
        </div>

        <div className="flex items-center gap-2 text-xs font-semibold">
          {['1. Setup', '2. Technical Q&A', '3. Live DSA', '4. Unified Report'].map((lbl, idx) => (
            <span
              key={lbl}
              className={`px-3 py-1.5 rounded-full border ${
                stage === idx
                  ? 'bg-indigo-600 text-white border-indigo-600'
                  : stage > idx
                  ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                  : 'bg-white text-slate-500 border-slate-200'
              }`}
            >
              {lbl}
            </span>
          ))}
        </div>
      </div>

      {error && (
        <div className="p-3.5 rounded-xl bg-rose-50 border border-rose-200 text-xs text-rose-700 font-medium">
          {error}
        </div>
      )}

      {stage === 0 && (
        <div className="bg-white rounded-2xl border border-slate-200 p-8 shadow-xs max-w-2xl space-y-4">
          <div className="flex items-center gap-2 text-indigo-700 font-bold">
            <Layers className="w-5 h-5" /> Integrated Assessment Setup
          </div>
          <p className="text-sm text-slate-600">
            Choose your target track and launch either the <strong>Fullscreen Proctored Live Exam</strong> (hides sidebar, activates camera & focus checks) or the inline guided flow.
          </p>
          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">Select Role for Technical Track</label>
            <select
              value={roleId}
              onChange={(e) => setRoleId(e.target.value)}
              className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm bg-white"
            >
              {(roles || []).map((r) => (
                <option key={r.id} value={r.id}>
                  {r.title}
                </option>
              ))}
            </select>
          </div>
          <div className="flex flex-wrap gap-3">
            <button
              onClick={launchFullscreenExam}
              className="px-5 py-2.5 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 text-white text-sm font-semibold inline-flex items-center gap-2"
            >
              <Maximize2 className="w-4 h-4" /> Launch Fullscreen Proctored Exam
            </button>
            <button
              onClick={beginInline}
              className="px-5 py-2.5 rounded-xl border border-slate-200 bg-slate-50 hover:bg-slate-100 text-slate-800 text-sm font-semibold"
            >
              Start Inline Guided Mode
            </button>
          </div>
        </div>
      )}

      {stage === 1 && session && (
        <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-xs space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="font-bold text-slate-900">Stage 2 · Resume & Technical Questions ({session.role_title})</h3>
            <button onClick={() => setStage(2)} className="text-xs font-semibold text-indigo-600 hover:underline">
              Proceed to DSA Challenge →
            </button>
          </div>

          <div className="space-y-3 max-h-80 overflow-y-auto">
            {session.transcript.map((t, i) => (
              <div key={i} className={`p-3.5 rounded-xl text-sm ${t.sender === 'interviewer' ? 'bg-indigo-50 border border-indigo-100' : 'bg-slate-100'}`}>
                <div className="text-[10px] font-bold uppercase text-slate-500 mb-1">{t.sender}</div>
                <p className="whitespace-pre-wrap">{t.text}</p>
                {t.sender === 'interviewer' && t.focus_guide && (
                  <div className="mt-2 text-xs text-indigo-800 bg-white/80 border border-indigo-100 rounded-lg px-3 py-1.5">
                    <strong>What to cover:</strong> {t.focus_guide}
                  </div>
                )}
              </div>
            ))}
          </div>

          <form onSubmit={submitAnswer} className="flex gap-2">
            <textarea
              rows={3}
              value={answer}
              onChange={(e) => setAnswer(e.target.value)}
              placeholder="Write your technical answer..."
              className="flex-1 rounded-xl border border-slate-200 p-3 text-sm"
            />
            <button type="submit" className="px-5 rounded-xl bg-indigo-600 text-white text-sm font-semibold">
              Submit Answer
            </button>
          </form>
        </div>
      )}

      {stage === 2 && (
        <div className="space-y-4">
          <div className="p-4 rounded-xl bg-indigo-50 border border-indigo-200 flex items-center justify-between">
            <span className="text-xs font-semibold text-indigo-900">
              Stage 3 · Live DSA Coding Challenge (hints disabled in assessment mode). Submit a solution below, then finalize your report.
            </span>
            <button onClick={finishCombined} className="px-4 py-2 rounded-full bg-gradient-to-r from-[#6344F5] to-[#8B5CF6] hover:brightness-105 text-white text-xs font-semibold transition shadow-sm">
              Finalize Combined Report
            </button>
          </div>
          <CodingArenaPage
            onRefresh={onRefresh}
            assessmentMode={true}
            onSubmitted={(res) => setCodingSummary(res)}
          />
        </div>
      )}

      {stage === 3 && (
        <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-xs space-y-5">
          <div className="flex items-center gap-2 text-emerald-700 font-bold text-lg">
            <CheckCircle2 className="w-6 h-6" /> Combined Technical Interview Complete
          </div>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="p-4 rounded-xl bg-slate-50 border border-slate-200">
              <div className="text-xs font-semibold uppercase text-slate-500">Technical Q&A Score</div>
              <div className="text-3xl font-bold text-indigo-600 mt-1">{session?.overall_score || 0}/100</div>
              <div className="text-xs text-slate-500 mt-1">Evaluated across 6 rubric dimensions</div>
            </div>
            <div className="p-4 rounded-xl bg-slate-50 border border-slate-200">
              <div className="text-xs font-semibold uppercase text-slate-500">Live DSA Coding Result</div>
              <div className="text-2xl font-bold text-slate-900 mt-1">{codingSummary ? codingSummary.status : 'Skipped'}</div>
              <div className="text-xs text-slate-500 mt-1">
                {codingSummary ? `${codingSummary.passed_count}/${codingSummary.total_count} cases (${codingSummary.runtime_ms} ms)` : 'No submission recorded'}
              </div>
            </div>
            <div className="p-4 rounded-xl bg-slate-50 border border-slate-200">
              <div className="text-xs font-semibold uppercase text-slate-500 flex items-center gap-1">
                <ShieldCheck className="w-3.5 h-3.5 text-indigo-600" /> Integrity Review Events
              </div>
              <div className="text-3xl font-bold text-slate-900 mt-1">{proctorSummary?.review_count ?? 0}</div>
              <div className="text-xs text-slate-500 mt-1">Observable events flagged for human review</div>
            </div>
          </div>
          <button onClick={() => setStage(0)} className="px-4 py-2 rounded-xl bg-indigo-600 text-white text-xs font-semibold">
            Start New Combined Assessment
          </button>
        </div>
      )}
    </div>
  );
}
