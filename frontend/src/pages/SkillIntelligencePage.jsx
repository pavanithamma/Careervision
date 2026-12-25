import { useEffect, useState } from 'react';
import { Award, CheckCircle2, Network, RefreshCw, ShieldAlert, XCircle } from 'lucide-react';
import { api } from '../api';

export default function SkillIntelligencePage({ data, onRefresh, onNavigate }) {
  const { roles, profile } = data;
  const [selectedRoleId, setSelectedRoleId] = useState(
    roles?.find((r) => r.title === profile?.target_role)?.id || roles?.[0]?.id || 'ml_engineer'
  );
  const [intel, setIntel] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [activeQuizSkill, setActiveQuizSkill] = useState('');
  const [quizAnswers, setQuizAnswers] = useState({});
  const [quizResult, setQuizResult] = useState(null);
  const [submittingQuiz, setSubmittingQuiz] = useState(false);
  const [generatingQuiz, setGeneratingQuiz] = useState(false);
  const [quizInfo, setQuizInfo] = useState('');

  const loadIntel = async (rid) => {
    setLoading(true);
    setError('');
    try {
      const res = await api.getSkillIntelligence(rid);
      setIntel(res);
      if (res.quizzes?.length && (!activeQuizSkill || !res.quizzes.some((q) => q.skill === activeQuizSkill))) {
        setActiveQuizSkill(res.quizzes[0].skill);
      }
    } catch (err) {
      setError(err.message || 'Failed to load Skill Intelligence.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadIntel(selectedRoleId);
  }, [selectedRoleId]);

  const activeQuiz = intel?.quizzes?.find((q) => q.skill === activeQuizSkill);

  const handleGenerateFreshQuiz = async () => {
    if (!activeQuizSkill) return;
    setGeneratingQuiz(true);
    setError('');
    setQuizInfo('');
    try {
      const res = await api.generateSkillQuiz(activeQuizSkill);
      setQuizAnswers({});
      setQuizResult(null);
      if (res.generated) {
        setQuizInfo(`Generated ${res.question_count} fresh questions for ${res.skill}.`);
        await loadIntel(selectedRoleId);
      } else {
        setQuizInfo(res.message || 'Using curated question bank.');
      }
    } catch (err) {
      setError(err.message || 'Failed to generate new questions.');
    } finally {
      setGeneratingQuiz(false);
    }
  };

  const handleQuizSubmit = async (e) => {
    e.preventDefault();
    if (!activeQuiz) return;
    setSubmittingQuiz(true);
    setError('');
    try {
      const indices = activeQuiz.questions.map((q) => quizAnswers[q.index] ?? -1);
      const res = await api.submitQuiz(activeQuiz.skill, indices);
      setQuizResult(res);
      await loadIntel(selectedRoleId);
      await onRefresh();
    } catch (err) {
      setError(err.message || 'Failed to grade skill quiz.');
    } finally {
      setSubmittingQuiz(false);
    }
  };

  const graph = intel?.graph;
  const nodeMap = {};
  (graph?.nodes || []).forEach((n) => {
    nodeMap[n.id] = n;
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <span className="text-xs font-bold uppercase tracking-wider text-indigo-600">Module 02</span>
          <h2 className="text-2xl font-bold text-slate-900">AI Skill Intelligence & Knowledge Graph</h2>
          <p className="text-sm text-slate-500">
            Distinguishes resume-claimed skills from assessment-demonstrated skills, maps a NetworkX Knowledge Graph, and prioritizes role gaps.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select
            value={selectedRoleId}
            onChange={(e) => setSelectedRoleId(e.target.value)}
            className="rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-sm font-medium"
          >
            {(roles || []).map((r) => (
              <option key={r.id} value={r.id}>
                {r.title}
              </option>
            ))}
          </select>
          {onNavigate && (
            <button
              type="button"
              onClick={() => onNavigate('learning')}
              className="px-4 py-2 rounded-full bg-gradient-to-r from-[#6344F5] to-[#8B5CF6] text-white hover:brightness-105 text-xs font-semibold transition shadow-sm"
            >
              Open 4-Week Roadmap →
            </button>
          )}
        </div>
      </div>

      {error && (
        <div className="p-4 rounded-xl bg-rose-50 border border-rose-200 text-sm text-rose-700 font-medium">
          {error}
        </div>
      )}

      {loading && !intel ? (
        <div className="bg-white rounded-2xl border border-slate-200 p-10 text-center text-sm text-slate-500">
          Loading Skill Intelligence and Knowledge Graph...
        </div>
      ) : (
        <>
          {/* Claimed vs Demonstrated Ledger + Verification Quiz */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            <div className="lg:col-span-7 bg-white rounded-2xl border border-slate-200 p-6 shadow-xs">
              <h3 className="font-bold text-slate-900 mb-1">Claimed vs. Demonstrated Skill Evidence</h3>
              <p className="text-xs text-slate-500 mb-4">
                Skills parsed from a resume start as <strong>Claimed</strong> (45% confidence). Passing a verification quiz or DSA challenge upgrades them to <strong>Demonstrated</strong>.
              </p>
              <div className="overflow-x-auto max-h-80 overflow-y-auto">
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-50 text-slate-500 uppercase">
                    <tr>
                      <th className="py-2.5 px-3">Skill</th>
                      <th className="py-2.5 px-3">Status</th>
                      <th className="py-2.5 px-3">Level</th>
                      <th className="py-2.5 px-3">Confidence</th>
                      <th className="py-2.5 px-3">Evidence</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {(intel?.ledger || []).map((item) => (
                      <tr key={item.skill}>
                        <td className="py-2.5 px-3 font-semibold text-slate-800">{item.skill}</td>
                        <td className="py-2.5 px-3">
                          <span
                            className={`px-2 py-0.5 rounded-full font-semibold ${
                              item.status === 'Demonstrated'
                                ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                                : item.status === 'In Progress'
                                ? 'bg-amber-50 text-amber-700 border border-amber-200'
                                : 'bg-slate-100 text-slate-600'
                            }`}
                          >
                            {item.status}
                          </span>
                        </td>
                        <td className="py-2.5 px-3 text-slate-600">{item.proficiency}</td>
                        <td className="py-2.5 px-3 font-semibold text-indigo-700">{item.confidence}%</td>
                        <td className="py-2.5 px-3 text-slate-500">{item.sources?.join(', ')}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                {!intel?.ledger?.length && (
                  <p className="text-xs text-slate-400 py-8 text-center">
                    No skills tracked yet. Upload a resume in Module 01 or pass a verification quiz on the right.
                  </p>
                )}
              </div>
            </div>

            {/* Technical Verification Quiz */}
            <div className="lg:col-span-5 bg-white rounded-2xl border border-slate-200 p-6 shadow-xs space-y-4">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Award className="w-5 h-5 text-violet-600 shrink-0" />
                  <h3 className="font-bold text-slate-900">Skill Verification Assessment</h3>
                </div>
                <div className="flex items-center gap-1.5">
                  <select
                    value={activeQuizSkill}
                    onChange={(e) => {
                      setActiveQuizSkill(e.target.value);
                      setQuizAnswers({});
                      setQuizResult(null);
                      setQuizInfo('');
                    }}
                    className="rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-semibold bg-white max-w-[170px]"
                  >
                    {(intel?.quizzes || []).map((q) => (
                      <option key={q.skill} value={q.skill}>
                        {q.skill} ({q.badge})
                      </option>
                    ))}
                  </select>
                  {intel?.llm_enabled && (
                    <button
                      type="button"
                      onClick={handleGenerateFreshQuiz}
                      disabled={generatingQuiz || !activeQuizSkill}
                      title="Generate fresh AI questions for this skill"
                      className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-violet-50 text-violet-700 border border-violet-200 text-xs font-semibold hover:bg-violet-100 disabled:opacity-50"
                    >
                      <RefreshCw className={`w-3.5 h-3.5 ${generatingQuiz ? 'animate-spin' : ''}`} />
                      New Set
                    </button>
                  )}
                </div>
              </div>
              {quizInfo && (
                <div className="p-2.5 rounded-lg bg-violet-50 border border-violet-200 text-[11px] text-violet-800 font-medium">
                  {quizInfo}
                </div>
              )}

              {activeQuiz && (
                <form onSubmit={handleQuizSubmit} className="space-y-3">
                  {activeQuiz.questions.map((q) => (
                    <div key={q.index} className="p-3 rounded-xl bg-slate-50 border border-slate-200/70 space-y-2">
                      <p className="text-xs font-semibold text-slate-800">
                        {q.index + 1}. {q.question}
                      </p>
                      <div className="space-y-1">
                        {q.options.map((opt, oi) => (
                          <label key={oi} className="flex items-center gap-2 text-xs text-slate-700 cursor-pointer">
                            <input
                              type="radio"
                              name={`quiz_${activeQuiz.skill}_${q.index}`}
                              checked={quizAnswers[q.index] === oi}
                              onChange={() => setQuizAnswers({ ...quizAnswers, [q.index]: oi })}
                              className="accent-indigo-600"
                            />
                            <span>{opt}</span>
                          </label>
                        ))}
                      </div>
                    </div>
                  ))}
                  <button
                    type="submit"
                    disabled={submittingQuiz}
                    className="w-full py-2.5 rounded-xl bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700 disabled:opacity-60"
                  >
                    {submittingQuiz ? 'Grading...' : `Verify ${activeQuiz.skill} Skill`}
                  </button>
                </form>
              )}

              {quizResult && (
                <div className="p-3.5 rounded-xl bg-indigo-50 border border-indigo-200 text-xs space-y-2">
                  <div className="font-bold text-indigo-900">
                    Result: {quizResult.correct}/{quizResult.total} ({quizResult.score_pct}%) → {quizResult.status} ({quizResult.proficiency})
                  </div>
                  <div className="space-y-1">
                    {quizResult.review?.map((r, ri) => (
                      <div key={ri} className="flex items-start gap-1.5 text-[11px] text-slate-700">
                        {r.is_correct ? (
                          <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 shrink-0 mt-0.5" />
                        ) : (
                          <XCircle className="w-3.5 h-3.5 text-rose-600 shrink-0 mt-0.5" />
                        )}
                        <span>
                          Q{ri + 1}: {!r.is_correct ? `Correct answer: ${r.correct_option}` : 'Correct'}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>

          {/* Knowledge Graph */}
          <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-xs">
            <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 mb-4">
              <div className="flex items-center gap-2">
                <Network className="w-5 h-5 text-indigo-600" />
                <h3 className="font-bold text-slate-900">Skill–Career Knowledge Graph (NetworkX)</h3>
              </div>
              <div className="flex flex-wrap gap-3 text-[11px] font-medium">
                <span className="inline-flex items-center gap-1"><span className="w-2.5 h-2.5 rounded-full bg-emerald-500" /> Demonstrated</span>
                <span className="inline-flex items-center gap-1"><span className="w-2.5 h-2.5 rounded-full bg-indigo-500" /> Claimed</span>
                <span className="inline-flex items-center gap-1"><span className="w-2.5 h-2.5 rounded-full bg-rose-400" /> Missing</span>
                <span className="inline-flex items-center gap-1"><span className="w-2.5 h-2.5 rounded-full bg-violet-600" /> Career Role</span>
              </div>
            </div>

            {graph && (
              <div className="w-full overflow-x-auto border border-slate-100 rounded-xl bg-slate-50/70 p-2">
                <svg viewBox="0 0 960 480" className="w-full h-[400px]">
                  {graph.edges.map((e, i) => {
                    const s = nodeMap[e.source];
                    const t = nodeMap[e.target];
                    if (!s || !t) return null;
                    return (
                      <line
                        key={i}
                        x1={s.x * 960}
                        y1={s.y * 480}
                        x2={t.x * 960}
                        y2={t.y * 480}
                        stroke={e.relation === 'DEMONSTRATED' ? '#10b981' : e.relation === 'CORE_REQUIRED' ? '#94a3b8' : '#cbd5e1'}
                        strokeWidth={e.weight > 1 ? 1.8 : 1}
                        strokeOpacity={0.65}
                      />
                    );
                  })}
                  {graph.nodes.map((n) => {
                    const cx = n.x * 960;
                    const cy = n.y * 480;
                    let fill = '#6366f1';
                    if (n.kind === 'student') fill = '#1d4ed8';
                    else if (n.kind === 'role') fill = '#7c3aed';
                    else if (n.status === 'Demonstrated') fill = '#10b981';
                    else if (n.status === 'Missing') fill = '#fb7185';
                    return (
                      <g key={n.id}>
                        <circle cx={cx} cy={cy} r={n.kind === 'skill' ? 7 : 10} fill={fill} stroke="#ffffff" strokeWidth="2" />
                        <text
                          x={n.kind === 'role' ? cx + 14 : n.kind === 'student' ? cx - 6 : cx + 11}
                          y={cy + 4}
                          fontSize="11"
                          fontWeight={n.kind === 'skill' ? '500' : '700'}
                          fill="#1e293b"
                        >
                          {n.label}
                        </text>
                      </g>
                    );
                  })}
                </svg>
              </div>
            )}
          </div>

          {/* Prioritized Gap Table */}
          {intel?.gap && (
            <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-xs space-y-4">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <ShieldAlert className="w-5 h-5 text-amber-500" />
                  <h3 className="font-bold text-slate-900">
                    Prioritized Skill Gaps for {intel.gap.role_title} ({intel.gap.match_percentage}% Ready)
                  </h3>
                </div>
                <span className="text-xs font-semibold text-slate-500">
                  Core Met: {intel.gap.core_match_count}/{intel.gap.core_total_count}
                </span>
              </div>
              {intel.gap.prioritized_gaps?.length ? (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-slate-50 text-slate-500 uppercase">
                      <tr>
                        <th className="py-2.5 px-3">Missing Skill</th>
                        <th className="py-2.5 px-3">Priority</th>
                        <th className="py-2.5 px-3">Category</th>
                        <th className="py-2.5 px-3">Rationale</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {intel.gap.prioritized_gaps.map((g) => (
                        <tr key={g.skill}>
                          <td className="py-2.5 px-3 font-semibold text-slate-900">{g.skill}</td>
                          <td className="py-2.5 px-3">
                            <span
                              className={`px-2 py-0.5 rounded-full font-semibold ${
                                g.priority.startsWith('High') ? 'bg-rose-50 text-rose-700' : 'bg-amber-50 text-amber-700'
                              }`}
                            >
                              {g.priority}
                            </span>
                          </td>
                          <td className="py-2.5 px-3 text-slate-600">{g.category}</td>
                          <td className="py-2.5 px-3 text-slate-600">{g.reason}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <div className="flex items-center gap-2 text-sm text-emerald-700 font-medium">
                  <CheckCircle2 className="w-4 h-4" /> All listed core and secondary skills for this role are covered!
                </div>
              )}
            </div>
          )}
        </>
      )}
    </div>
  );
}
