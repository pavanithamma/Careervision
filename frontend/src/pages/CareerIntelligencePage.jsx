import { useEffect, useState } from 'react';
import { Compass, FileUp, GitCompare, Lightbulb, Sparkles } from 'lucide-react';
import {
  PolarAngleAxis,
  PolarGrid,
  PolarRadiusAxis,
  Radar,
  RadarChart,
  ResponsiveContainer,
  Tooltip,
} from 'recharts';
import { api } from '../api';
import { useTheme } from '../context/ThemeContext';

export default function CareerIntelligencePage({ data, onRefresh, initialTab = 'resume' }) {
  const { isDark } = useTheme();
  const { latest_resume, recommendations, roles, riasec_questions, profile, target_gap } = data;
  const [tab, setTab] = useState(initialTab);
  const [uploading, setUploading] = useState(false);
  const [dragActive, setDragActive] = useState(false);
  const [uploadError, setUploadError] = useState('');
  const [uploadSuccess, setUploadSuccess] = useState('');

  useEffect(() => {
    setTab(initialTab);
  }, [initialTab]);

  // RIASEC state
  const [riasecAnswers, setRiasecAnswers] = useState(() => {
    const init = {};
    (riasec_questions || []).forEach((q) => {
      init[q.id] = 3;
    });
    return init;
  });
  const [riasecResult, setRiasecResult] = useState(null);

  // Compare & Counterfactual state
  const [compareIds, setCompareIds] = useState(() => (roles || []).slice(0, 3).map((r) => r.id));
  const [comparison, setComparison] = useState([]);
  const [counterfactual, setCounterfactual] = useState(null);
  const [cfRoleId, setCfRoleId] = useState(recommendations?.[0]?.id || roles?.[0]?.id || 'ml_engineer');

  const processResumeFile = async (file) => {
    if (!file) return;
    setUploading(true);
    setUploadError('');
    setUploadSuccess('');
    try {
      const res = await api.uploadResume(file);
      setUploadSuccess(`Parsed ${res.filename} (${res.word_count} words, ${res.extracted?.skills?.length || 0} skills detected).`);
      await onRefresh();
    } catch (err) {
      setUploadError(err.message);
    } finally {
      setUploading(false);
    }
  };

  const handleFileUpload = async (e) => {
    const file = e.target.files?.[0];
    await processResumeFile(file);
  };

  const handleDrop = async (e) => {
    e.preventDefault();
    setDragActive(false);
    const file = e.dataTransfer?.files?.[0];
    await processResumeFile(file);
  };

  const resumeEx = latest_resume?.extracted || {};
  const resumeScore = latest_resume
    ? Math.min(
        100,
        ((resumeEx.skills || []).length >= 3 ? 25 : (resumeEx.skills || []).length * 6) +
          ((resumeEx.education || []).length > 0 ? 15 : 0) +
          ((resumeEx.projects || []).length > 0 ? 15 : 0) +
          ((resumeEx.experience || []).length > 0 ? 15 : 0) +
          ((resumeEx.certifications || []).length > 0 ? 10 : 0) +
          (target_gap?.match_percentage ? Math.round((target_gap.match_percentage / 100) * 20) : 0)
      )
    : 0;
  const resumeSuggestions = latest_resume
    ? [
        ...(target_gap?.missing_core?.length
          ? [`Add or verify priority core skills for ${target_gap.role_title}: ${target_gap.missing_core.slice(0, 4).join(', ')}.`]
          : []),
        ...(!(resumeEx.projects || []).length ? ['Include 2–3 quantified technical projects detailing architecture and measurable impact.'] : []),
        ...(!(resumeEx.experience || []).length ? ['Add internships, open-source contributions, or academic lab experience if available.'] : []),
        ...(!(resumeEx.certifications || []).length ? ['Highlight relevant technical certifications or completed specialization coursework.'] : []),
      ]
    : [];

  const handleRiasecSubmit = async (e) => {
    e.preventDefault();
    const res = await api.submitRiasec(riasecAnswers);
    setRiasecResult(res);
    await onRefresh();
  };

  const handleCompare = async () => {
    if (!compareIds.length) return;
    const res = await api.compareRoles(compareIds);
    setComparison(res.comparison || []);
  };

  const handleCounterfactual = async (roleId) => {
    setCfRoleId(roleId);
    const res = await api.getCounterfactual(roleId);
    setCounterfactual(res);
  };

  const activeRiasec = riasecResult?.scores || profile?.riasec || {};
  const radarData = Object.entries(activeRiasec).map(([dim, val]) => ({ dimension: dim, score: val }));

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <span className="text-xs font-bold uppercase tracking-wider text-indigo-600">Module 01</span>
          <h2 className="text-2xl font-bold text-slate-900">AI Career Intelligence</h2>
          <p className="text-sm text-slate-500">
            Resume NLP extraction, CS engineering work-style profiling, explainable recommendations, and counterfactual skill simulation.
          </p>
        </div>

        <div className="flex bg-white border border-slate-200 rounded-xl p-1 gap-1 shadow-xs">
          {[
            { id: 'resume', label: 'Resume Analyzer' },
            { id: 'riasec', label: 'CS Work-Style Quiz' },
            { id: 'recommendations', label: 'Explainable Matches' },
            { id: 'compare', label: 'Compare & What-If' },
          ].map((t) => (
            <button
              key={t.id}
              onClick={() => setTab(t.id)}
              className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold transition ${
                tab === t.id ? 'bg-indigo-600 text-white' : 'text-slate-600 hover:bg-slate-50'
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>
      </div>

      {tab === 'resume' && (
        <div className="space-y-6">
          <div className="glass-card p-6">
            <label
              onDragOver={(e) => {
                e.preventDefault();
                setDragActive(true);
              }}
              onDragLeave={() => setDragActive(false)}
              onDrop={handleDrop}
              className={`flex flex-col items-center justify-center border-2 border-dashed rounded-2xl p-9 cursor-pointer transition ${
                dragActive
                  ? 'border-[var(--cv-accent)] bg-[var(--cv-soft)]'
                  : 'border-[var(--cv-border)] bg-[var(--cv-subtle)] hover:bg-[var(--cv-soft)]'
              }`}
            >
              <div className="h-12 w-12 rounded-2xl bg-[var(--cv-soft)] border border-[var(--cv-border)] flex items-center justify-center text-[var(--cv-ink)] mb-3">
                <FileUp className="w-6 h-6" />
              </div>
              <span className="text-sm font-semibold text-[var(--cv-ink)]">
                {uploading ? 'Extracting text and analyzing skills...' : 'Drag & drop your PDF or DOCX resume, or click to browse'}
              </span>
              <span className="text-xs text-[var(--cv-muted)] mt-1">
                Supported formats: PDF, DOCX (max 5 MB) • Extracted locally via PyMuPDF / python-docx
              </span>
              {uploading && (
                <div className="mt-4 w-56 h-2 rounded-full bg-[var(--cv-soft)] overflow-hidden">
                  <div className="h-full w-2/3 rounded-full bg-[var(--cv-accent)] animate-pulse" />
                </div>
              )}
              <input type="file" accept=".pdf,.docx" onChange={handleFileUpload} className="hidden" disabled={uploading} />
            </label>
            {uploadError && <p className="mt-3 text-sm text-rose-700 font-medium">{uploadError}</p>}
            {uploadSuccess && <p className="mt-3 text-sm text-[var(--cv-ink)] font-medium">{uploadSuccess}</p>}
          </div>

          {latest_resume && (
            <>
              {/* AI Resume Score + Missing Skills & Improvement Suggestions */}
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
                <div className="lg:col-span-4 glass-sage p-6 flex flex-col justify-between space-y-4">
                  <div>
                    <div className="text-xs font-semibold uppercase tracking-wider text-[var(--cv-muted)]">
                      AI Resume Completeness &amp; Fit
                    </div>
                    <div className="text-4xl font-bold text-[var(--cv-ink)] mt-2">{resumeScore}/100</div>
                    <div className="mt-2 h-2 w-full rounded-full bg-[var(--cv-subtle)] overflow-hidden">
                      <div className="h-full rounded-full bg-gradient-to-r from-[#6344F5] to-[#8B5CF6]" style={{ width: `${resumeScore}%` }} />
                    </div>
                  </div>
                  <div className="text-xs text-[var(--cv-muted)] pt-2 border-t border-[var(--cv-border)]">
                    Active file: <strong className="text-[var(--cv-ink)]">{latest_resume.filename}</strong> ({latest_resume.word_count} words)
                  </div>
                </div>

                <div className="lg:col-span-4 glass-card p-6 space-y-2.5">
                  <div className="text-xs font-semibold uppercase tracking-wider text-[var(--cv-muted)]">
                    Missing Skills ({target_gap?.role_title || 'Target Role'})
                  </div>
                  {target_gap?.missing_core?.length || target_gap?.missing_secondary?.length ? (
                    <div className="flex flex-wrap gap-1.5">
                      {(target_gap.missing_core || []).map((sk) => (
                        <span key={sk} className="px-2.5 py-1 rounded-full text-xs font-semibold bg-gradient-to-r from-[#6344F5] to-[#8B5CF6] text-white">
                          {sk} (Core)
                        </span>
                      ))}
                      {(target_gap.missing_secondary || []).slice(0, 5).map((sk) => (
                        <span key={sk} className="px-2.5 py-1 rounded-full text-xs font-medium bg-[var(--cv-subtle)] text-[var(--cv-muted)] border border-[var(--cv-border)]">
                          {sk}
                        </span>
                      ))}
                    </div>
                  ) : (
                    <p className="text-xs text-[var(--cv-ink)] font-medium">All target role skills covered on your resume.</p>
                  )}
                </div>

                <div className="lg:col-span-4 glass-card p-6 space-y-2.5">
                  <div className="text-xs font-semibold uppercase tracking-wider text-[var(--cv-muted)]">
                    Improvement Suggestions
                  </div>
                  {resumeSuggestions.length > 0 ? (
                    <ul className="space-y-1.5 text-xs text-[var(--cv-ink)] list-disc pl-4">
                      {resumeSuggestions.slice(0, 3).map((tip, idx) => (
                        <li key={idx}>{tip}</li>
                      ))}
                    </ul>
                  ) : (
                    <p className="text-xs text-[var(--cv-ink)] font-medium">Strong section coverage detected across skills, education, and experience.</p>
                  )}
                </div>
              </div>

              <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
                <div className="lg:col-span-5 glass-card p-6 space-y-4">
                  <div className="flex items-center justify-between">
                    <h3 className="font-bold text-[var(--cv-ink)]">Identified Skills ({latest_resume.extracted?.skills?.length || 0})</h3>
                    <span className="text-xs px-2.5 py-1 rounded-full bg-[var(--cv-soft)] text-[var(--cv-ink)] font-medium">
                      {latest_resume.word_count} words
                    </span>
                  </div>
                  <div className="space-y-3">
                    {Object.entries(latest_resume.extracted?.skills_by_category || {}).map(([cat, list]) => (
                      <div key={cat}>
                        <div className="text-xs font-semibold text-[var(--cv-muted)] mb-1.5">{cat}</div>
                        <div className="flex flex-wrap gap-1.5">
                          {list.map((s) => (
                            <span key={s} className="px-2.5 py-1 rounded-full text-xs font-medium bg-[var(--cv-soft)] text-[var(--cv-ink)]">
                              {s}
                            </span>
                          ))}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>

                <div className="lg:col-span-7 glass-card p-6 grid grid-cols-1 md:grid-cols-2 gap-5">
                  {[
                    { title: 'Education', items: latest_resume.extracted?.education },
                    { title: 'Experience & Internships', items: latest_resume.extracted?.experience },
                    { title: 'Projects', items: latest_resume.extracted?.projects },
                    { title: 'Certifications', items: latest_resume.extracted?.certifications },
                  ].map((sec) => (
                    <div key={sec.title} className="bg-[var(--cv-subtle)] rounded-xl p-4 border border-[var(--cv-border)]">
                      <h4 className="text-xs font-bold uppercase tracking-wider text-[var(--cv-ink)] mb-2">{sec.title}</h4>
                      {sec.items?.length ? (
                        <ul className="space-y-1.5 text-xs text-[var(--cv-ink)] list-disc pl-4">
                          {sec.items.slice(0, 6).map((line, i) => (
                            <li key={i}>{line}</li>
                          ))}
                        </ul>
                      ) : (
                        <p className="text-xs text-[var(--cv-muted)]">No explicit entries detected.</p>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            </>
          )}
        </div>
      )}

      {tab === 'riasec' && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <form onSubmit={handleRiasecSubmit} className="lg:col-span-7 bg-white rounded-2xl border border-slate-200 p-6 shadow-xs space-y-4">
            <div className="flex items-center gap-2">
              <Compass className="w-5 h-5 text-indigo-600" />
              <h3 className="font-bold text-slate-900">CS Engineering Work-Style Profiler (1 = Disagree, 5 = Strongly Agree)</h3>
            </div>
            <div className="space-y-3 max-h-[520px] overflow-y-auto pr-2">
              {(riasec_questions || []).map((q, idx) => (
                <div key={q.id} className="p-3.5 rounded-xl bg-slate-50 border border-slate-200/70">
                  <div className="flex items-center justify-between mb-2">
                    <span className="text-[11px] font-bold uppercase text-indigo-600">{q.dimension}</span>
                    <span className="text-xs font-semibold text-slate-700">Score: {riasecAnswers[q.id] || 3} / 5</span>
                  </div>
                  <p className="text-sm text-slate-800 mb-2">
                    {idx + 1}. {q.prompt}
                  </p>
                  <input
                    type="range"
                    min="1"
                    max="5"
                    value={riasecAnswers[q.id] || 3}
                    onChange={(e) => setRiasecAnswers({ ...riasecAnswers, [q.id]: Number(e.target.value) })}
                    className="w-full accent-[#6344F5]"
                  />
                </div>
              ))}
            </div>
            <button type="submit" className="px-5 py-2.5 rounded-full bg-gradient-to-r from-[#6344F5] to-[#8B5CF6] text-white text-sm font-semibold hover:brightness-105 transition shadow-sm">
              Compute CS Work-Style Profile
            </button>
          </form>

          <div className="lg:col-span-5 bg-white rounded-2xl border border-slate-200 p-6 shadow-xs flex flex-col justify-between">
            <div>
              <h3 className="font-bold text-[var(--cv-ink)] mb-1">CS Engineering Radar Profile</h3>
              <p className="text-xs text-[var(--cv-muted)] mb-4">
                Your engineering preferences directly weight career compatibility scores in Explainable Matches.
              </p>
              {radarData.length ? (
                <div className="h-72">
                  <ResponsiveContainer width="100%" height="100%">
                    <RadarChart data={radarData}>
                      <PolarGrid stroke={isDark ? 'rgba(196,181,253,0.16)' : 'rgba(99,68,245,0.14)'} />
                      <PolarAngleAxis dataKey="dimension" tick={{ fontSize: 11, fill: isDark ? '#F5F3FF' : '#17152B' }} />
                      <PolarRadiusAxis domain={[0, 100]} tick={{ fontSize: 10, fill: isDark ? '#B6B1D4' : '#5F5D75' }} />
                      <Radar dataKey="score" stroke={isDark ? '#8B6EFF' : '#6344F5'} fill={isDark ? '#8B6EFF' : '#6344F5'} fillOpacity={0.32} />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: isDark ? 'rgba(22,19,44,0.96)' : 'rgba(255,255,255,0.96)',
                          borderColor: isDark ? 'rgba(196,181,253,0.24)' : 'rgba(99,68,245,0.18)',
                          borderRadius: '16px',
                          color: isDark ? '#F5F3FF' : '#17152B',
                        }}
                      />
                    </RadarChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <div className="py-16 text-center text-sm text-slate-400">Complete the quiz to view your CS engineering radar.</div>
              )}
            </div>
            {riasecResult && (
              <div className="mt-4 p-4 rounded-xl bg-indigo-50 border border-indigo-200">
                <div className="text-xs font-bold uppercase text-indigo-700">Top Profile: {riasecResult.holland_code}</div>
                <div className="text-xs text-indigo-900 mt-1">Top areas: {riasecResult.top_dimensions?.join(', ')}</div>
              </div>
            )}
          </div>
        </div>
      )}

      {tab === 'recommendations' && (
        <div className="space-y-4">
          <div className="p-4 rounded-xl bg-blue-50 border border-blue-200 text-xs text-blue-900 flex items-center gap-2">
            <Sparkles className="w-4 h-4 shrink-0 text-blue-600" />
            <span>
              Transparent feature attribution breaks down every recommendation into Core Skills, Secondary Skills, Verified Skill Bonus, TF-IDF Similarity, Interests, and CS Work-Style Fit.
            </span>
          </div>

          {(recommendations || []).map((rec, idx) => (
            <div key={rec.id} className="bg-white rounded-2xl border border-slate-200 p-6 shadow-xs space-y-4">
              <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="px-2.5 py-0.5 rounded-full bg-indigo-600 text-white text-xs font-bold">#{idx + 1}</span>
                    <h3 className="text-lg font-bold text-slate-900">{rec.title}</h3>
                    <span className="text-xs px-2.5 py-0.5 rounded-full bg-slate-100 text-slate-600">{rec.domain}</span>
                  </div>
                  <p className="text-sm text-slate-600 mt-1">{rec.description}</p>
                </div>
                <div className="text-right shrink-0">
                  <div className="text-3xl font-bold text-indigo-600">{rec.match_score}/100</div>
                  <div className="text-xs text-slate-500">Compatibility Score</div>
                </div>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-2 border-t border-slate-100">
                <div>
                  <div className="text-xs font-bold uppercase text-slate-500 mb-2">Feature Attribution Breakdown</div>
                  <div className="space-y-2">
                    {(rec.feature_contributions || []).map((fc) => (
                      <div key={fc.feature}>
                        <div className="flex justify-between text-xs mb-0.5">
                          <span className="text-slate-700 font-medium">{fc.feature}</span>
                          <span className="text-slate-600 font-semibold">
                            +{fc.contribution} / {fc.max}
                          </span>
                        </div>
                        <div className="h-2 rounded-full bg-[var(--cv-soft)] overflow-hidden">
                          <div
                            className="h-full rounded-full bg-gradient-to-r from-[#6344F5] to-[#8B5CF6]"
                            style={{ width: `${Math.min(100, (fc.contribution / fc.max) * 100)}%` }}
                          />
                        </div>
                      </div>
                    ))}
                  </div>
                </div>

                <div className="space-y-3">
                  <div>
                    <div className="text-xs font-bold uppercase text-emerald-700 mb-1.5">Matching Skills</div>
                    <div className="flex flex-wrap gap-1.5">
                      {rec.matching_skills?.length ? (
                        rec.matching_skills.map((s) => (
                          <span key={s} className="px-2.5 py-0.5 rounded-full text-xs bg-emerald-50 text-emerald-700 border border-emerald-200 font-medium">
                            {s} {rec.demonstrated_matches?.includes(s) ? '✓' : ''}
                          </span>
                        ))
                      ) : (
                        <span className="text-xs text-slate-400">None yet</span>
                      )}
                    </div>
                  </div>
                  <div>
                    <div className="text-xs font-bold uppercase text-rose-700 mb-1.5">Missing Skills</div>
                    <div className="flex flex-wrap gap-1.5">
                      {rec.missing_skills?.map((s) => (
                        <span key={s} className="px-2.5 py-0.5 rounded-full text-xs bg-rose-50 text-rose-700 border border-rose-200 font-medium">
                          {s}
                        </span>
                      ))}
                    </div>
                  </div>
                  <p className="text-xs text-slate-600 bg-slate-50 p-3 rounded-xl border border-slate-100">{rec.explanation}</p>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {tab === 'compare' && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div className="lg:col-span-7 bg-white rounded-2xl border border-slate-200 p-6 shadow-xs space-y-4">
            <div className="flex items-center gap-2">
              <GitCompare className="w-5 h-5 text-indigo-600" />
              <h3 className="font-bold text-slate-900">Side-by-Side Career Comparison</h3>
            </div>
            <div className="flex flex-wrap gap-2">
              {(roles || []).map((r) => {
                const selected = compareIds.includes(r.id);
                return (
                  <button
                    key={r.id}
                    onClick={() =>
                      setCompareIds((prev) =>
                        prev.includes(r.id) ? prev.filter((id) => id !== r.id) : prev.length < 3 ? [...prev, r.id] : prev
                      )
                    }
                    className={`px-3 py-1.5 rounded-xl text-xs font-medium border ${
                      selected ? 'bg-indigo-600 text-white border-indigo-600' : 'bg-slate-50 text-slate-700 border-slate-200'
                    }`}
                  >
                    {r.title}
                  </button>
                );
              })}
            </div>
            <button onClick={handleCompare} className="px-4 py-2 rounded-full bg-gradient-to-r from-[#6344F5] to-[#8B5CF6] hover:brightness-105 text-white text-xs font-semibold transition shadow-sm">
              Compare Selected Roles (up to 3)
            </button>

            {comparison.length > 0 && (
              <div className="grid grid-cols-1 md:grid-cols-3 gap-3 pt-2">
                {comparison.map((c) => (
                  <div key={c.id} className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-2">
                    <div className="font-bold text-sm text-slate-900">{c.title}</div>
                    <div className="text-2xl font-bold text-indigo-600">{c.match_score}%</div>
                    <div className="text-xs text-slate-600">Core Met: {c.core_met}</div>
                    <div className="text-xs text-slate-600">RIASEC Fit: {c.riasec_fit}%</div>
                    <div className="text-[11px] text-rose-700">Missing Core: {c.missing_core.join(', ') || 'None'}</div>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="lg:col-span-5 bg-white rounded-2xl border border-slate-200 p-6 shadow-xs space-y-4">
            <div className="flex items-center gap-2">
              <Lightbulb className="w-5 h-5 text-amber-500" />
              <h3 className="font-bold text-slate-900">Counterfactual "What-If" Simulator</h3>
            </div>
            <p className="text-xs text-slate-500">
              See how acquiring top missing skills shifts your match score for any target role.
            </p>
            <div className="flex gap-2">
              <select
                value={cfRoleId}
                onChange={(e) => handleCounterfactual(e.target.value)}
                className="flex-1 rounded-xl border border-slate-200 px-3 py-2 text-sm bg-white"
              >
                {(roles || []).map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.title}
                  </option>
                ))}
              </select>
              <button onClick={() => handleCounterfactual(cfRoleId)} className="px-4 py-2 rounded-xl bg-indigo-600 text-white text-xs font-semibold">
                Simulate
              </button>
            </div>

            {counterfactual && (
              <div className="space-y-2.5 pt-2">
                <div className="text-xs text-slate-600">
                  Current <strong>{counterfactual.role_title}</strong> match: <strong>{counterfactual.current_score}%</strong>
                </div>
                {counterfactual.scenarios.map((sc, i) => (
                  <div key={i} className="p-3.5 rounded-xl bg-emerald-50 border border-emerald-200">
                    <div className="text-xs font-semibold text-emerald-900">
                      + Add {sc.added_skills.join(', ')}
                    </div>
                    <div className="text-sm font-bold text-emerald-700 mt-1">
                      {sc.before_score}% → {sc.after_score}% (+{sc.uplift}%)
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
