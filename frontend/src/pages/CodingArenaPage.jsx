import { useEffect, useState } from 'react';
import Editor from '@monaco-editor/react';
import { CheckCircle2, Code2, Play, RefreshCw, Send, Sparkles, XCircle } from 'lucide-react';
import { api } from '../api';
import { useTheme } from '../context/ThemeContext';

const DIFF_FILTERS = ['All', 'Easy', 'Medium', 'Hard'];
const AI_CATEGORIES = ['Arrays', 'Strings', 'Two Pointers', 'Stacks', 'Searching', 'Sorting', 'Graphs', 'Dynamic Programming'];

export default function CodingArenaPage({ onRefresh, assessmentMode = false, onSubmitted }) {
  const { isDark } = useTheme();
  const [problems, setProblems] = useState([]);
  const [submissions, setSubmissions] = useState([]);
  const [selectedId, setSelectedId] = useState('');
  const [language, setLanguage] = useState('python');
  const [code, setCode] = useState('');
  const [running, setRunning] = useState(false);
  const [execResult, setExecResult] = useState(null);
  const [recommendedId, setRecommendedId] = useState('');

  // LeetCode-style filters & AI Problem Generator
  const [diffFilter, setDiffFilter] = useState('All');
  const [catFilter, setCatFilter] = useState('All');
  const [llmEnabled, setLlmEnabled] = useState(false);
  const [genDiff, setGenDiff] = useState('Medium');
  const [genCat, setGenCat] = useState('');
  const [generating, setGenerating] = useState(false);
  const [genError, setGenError] = useState('');

  const loadProblems = async (preferId = '') => {
    const res = await api.getDsaProblems();
    const list = res.problems || [];
    setProblems(list);
    setSubmissions(res.submissions || []);
    setRecommendedId(res.recommended_problem_id || '');
    setLlmEnabled(Boolean(res.llm_enabled));
    const targetId = preferId || selectedId;
    if (list.length && (!targetId || !list.some((p) => p.id === targetId))) {
      const initial = list.find((p) => p.id === res.recommended_problem_id) || list[0];
      setSelectedId(initial.id);
      setCode(initial.starter_code.python || '');
    } else if (preferId) {
      const picked = list.find((p) => p.id === preferId);
      if (picked) {
        setSelectedId(picked.id);
        setCode(picked.starter_code[language] || picked.starter_code.python || '');
      }
    }
  };

  useEffect(() => {
    loadProblems();
  }, []);

  const categories = ['All', ...Array.from(new Set(problems.map((p) => p.category).filter(Boolean)))];
  const filteredProblems = problems.filter((p) => {
    if (diffFilter !== 'All' && p.difficulty !== diffFilter) return false;
    if (catFilter !== 'All' && p.category !== catFilter) return false;
    return true;
  });
  const solvedCount = problems.filter((p) => p.solved).length;

  const currentProblem = problems.find((p) => p.id === selectedId);

  const handleGenerateProblem = async () => {
    setGenerating(true);
    setGenError('');
    try {
      const res = await api.generateDsaProblem(genDiff, genCat);
      if (res?.problem) {
        setDiffFilter('All');
        setCatFilter('All');
        setExecResult(null);
        await loadProblems(res.problem.id);
      }
    } catch (err) {
      setGenError(err.message || 'Could not generate AI problem.');
    } finally {
      setGenerating(false);
    }
  };

  const handleSelectProblem = (pid) => {
    const p = problems.find((item) => item.id === pid);
    setSelectedId(pid);
    setExecResult(null);
    if (p) {
      setCode(p.starter_code[language] || '');
    }
  };

  const handleLanguageChange = (lang) => {
    setLanguage(lang);
    setExecResult(null);
    if (currentProblem) {
      setCode(currentProblem.starter_code[lang] || '');
    }
  };

  const handleExecute = async (mode) => {
    if (!currentProblem) return;
    setRunning(true);
    try {
      const res = await api.executeCode({
        problem_id: currentProblem.id,
        language,
        code,
        mode,
        assessment_mode: assessmentMode,
      });
      setExecResult(res);
      if (mode === 'submit') {
        await loadProblems();
        if (onRefresh) await onRefresh();
        if (onSubmitted) onSubmitted(res);
      }
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-3">
        <div>
          <span className="text-xs font-bold uppercase tracking-wider text-indigo-600">Module 06</span>
          <h2 className="text-2xl font-bold text-slate-900">LeetCode-Style DSA Coding Arena</h2>
          <p className="text-sm text-slate-500">
            {problems.length} Easy/Medium/Hard challenges ({solvedCount} solved) · Python 3 &amp; Java Monaco Runner + AI Problem Generator.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select
            value={selectedId}
            onChange={(e) => handleSelectProblem(e.target.value)}
            className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm font-medium max-w-xs"
          >
            {(filteredProblems.length ? filteredProblems : problems).map((p) => (
              <option key={p.id} value={p.id}>
                {p.solved ? '✓ ' : p.ai_generated ? '✦ AI ' : p.id === recommendedId ? '★ Next: ' : ''}[{p.difficulty}] {p.title} ({p.category})
              </option>
            ))}
          </select>
          <select
            value={language}
            onChange={(e) => handleLanguageChange(e.target.value)}
            className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm font-semibold"
          >
            <option value="python">Python 3</option>
            <option value="java">Java</option>
          </select>
        </div>
      </div>

      {/* LeetCode Filter Bar & AI Problem Generator */}
      {!assessmentMode && (
        <div className="bg-white rounded-2xl border border-slate-200 p-3.5 shadow-xs flex flex-col xl:flex-row xl:items-center xl:justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <div className="flex bg-slate-100 p-1 rounded-xl gap-1">
              {DIFF_FILTERS.map((d) => (
                <button
                  key={d}
                  type="button"
                  onClick={() => setDiffFilter(d)}
                  className={`px-2.5 py-1 rounded-lg text-xs font-bold transition ${
                    diffFilter === d ? 'bg-white text-indigo-700 shadow-xs' : 'text-slate-600'
                  }`}
                >
                  {d}
                </button>
              ))}
            </div>
            <select
              value={catFilter}
              onChange={(e) => setCatFilter(e.target.value)}
              className="rounded-xl border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold"
            >
              {categories.map((c) => (
                <option key={c} value={c}>
                  Topic: {c}
                </option>
              ))}
            </select>
            <span className="text-xs font-semibold text-slate-500 px-2">
              Showing {filteredProblems.length} / {problems.length}
            </span>
          </div>

          {llmEnabled && (
            <div className="flex flex-wrap items-center gap-2">
              <select
                value={genDiff}
                onChange={(e) => setGenDiff(e.target.value)}
                className="rounded-xl border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold"
              >
                <option value="Easy">AI Difficulty: Easy</option>
                <option value="Medium">AI Difficulty: Medium</option>
                <option value="Hard">AI Difficulty: Hard</option>
              </select>
              <select
                value={genCat}
                onChange={(e) => setGenCat(e.target.value)}
                className="rounded-xl border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold"
              >
                <option value="">Any Topic</option>
                {AI_CATEGORIES.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
              <button
                type="button"
                onClick={handleGenerateProblem}
                disabled={generating}
                className="px-3.5 py-1.5 rounded-xl bg-gradient-to-r from-indigo-600 to-violet-600 text-white text-xs font-bold inline-flex items-center gap-1.5 hover:opacity-95 disabled:opacity-60"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${generating ? 'animate-spin' : ''}`} />
                {generating ? 'Generating & Verifying...' : 'New AI LeetCode Problem'}
              </button>
            </div>
          )}
        </div>
      )}

      {genError && (
        <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-xs text-rose-700 font-medium">
          {genError}
        </div>
      )}

      {currentProblem && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          {/* Left: Problem Prompt & Submission History */}
          <div className="lg:col-span-5 bg-white rounded-2xl border border-slate-200 p-6 shadow-xs space-y-4 max-h-[680px] overflow-y-auto">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2 min-w-0">
                <h3 className="text-lg font-bold text-slate-900 truncate">{currentProblem.title}</h3>
                {currentProblem.ai_generated && (
                  <span className="px-2 py-0.5 rounded-full bg-violet-50 text-violet-700 text-[10px] font-bold shrink-0">
                    AI Generated
                  </span>
                )}
              </div>
              <span
                className={`px-2.5 py-0.5 rounded-full text-xs font-bold shrink-0 ${
                  currentProblem.difficulty === 'Easy'
                    ? 'bg-emerald-50 text-emerald-700'
                    : currentProblem.difficulty === 'Hard'
                    ? 'bg-rose-50 text-rose-700'
                    : 'bg-amber-50 text-amber-700'
                }`}
              >
                {currentProblem.difficulty}
              </span>
            </div>

            <div className="flex gap-2 text-[11px] font-medium text-slate-500">
              <span className="px-2 py-0.5 rounded bg-slate-100">{currentProblem.category}</span>
              <span className="px-2 py-0.5 rounded bg-slate-100">Target Time: {currentProblem.target_time_complexity}</span>
              <span className="px-2 py-0.5 rounded bg-slate-100">{currentProblem.total_cases} Test Cases</span>
            </div>

            <p className="text-sm text-slate-700 leading-relaxed">{currentProblem.description}</p>

            <div className="space-y-2">
              <div className="text-xs font-bold uppercase text-slate-500">Examples</div>
              {currentProblem.examples.map((ex, i) => (
                <div key={i} className="p-3 rounded-xl bg-slate-50 border border-slate-200/70 text-xs font-mono space-y-1">
                  <div><strong>Input:</strong> {ex.input}</div>
                  <div><strong>Output:</strong> {ex.output}</div>
                </div>
              ))}
            </div>

            {!assessmentMode && currentProblem.hints?.length > 0 && (
              <details className="rounded-xl bg-indigo-50/50 border border-indigo-100 p-3 text-xs">
                <summary className="font-semibold text-indigo-800 cursor-pointer">Show Algorithmic Hints</summary>
                <ul className="mt-2 space-y-1 list-disc pl-4 text-indigo-900">
                  {currentProblem.hints.map((h, i) => (
                    <li key={i}>{h}</li>
                  ))}
                </ul>
              </details>
            )}

            <div className="pt-2 border-t border-slate-100">
              <div className="text-xs font-bold uppercase text-slate-500 mb-2">Recent Submissions</div>
              <div className="space-y-1.5 text-xs">
                {submissions.slice(0, 5).map((s) => (
                  <div key={s.id} className="flex items-center justify-between p-2 rounded-lg bg-slate-50">
                    <span className="font-medium text-slate-700 truncate">{s.problem_title} ({s.language})</span>
                    <span className={`font-bold ${s.status === 'Accepted' ? 'text-emerald-600' : 'text-rose-600'}`}>
                      {s.status} ({s.passed_count}/{s.total_count})
                    </span>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* Right: Monaco Editor & Output Console */}
          <div className="lg:col-span-7 space-y-4">
            <div className="bg-white rounded-2xl border border-slate-200 overflow-hidden shadow-xs">
              <div className="px-4 py-2.5 bg-[var(--cv-soft)] border-b border-[var(--cv-border)] text-[var(--cv-ink)] flex items-center justify-between text-xs">
                <span className="inline-flex items-center gap-1.5 font-semibold">
                  <Code2 className="w-4 h-4 text-[#8B4F67] dark:text-[#D6BCCF]" /> Monaco Editor ({language === 'python' ? 'Python 3' : 'Java'})
                </span>
                <div className="flex gap-2">
                  <button
                    onClick={() => handleExecute('run')}
                    disabled={running}
                    className="px-3 py-1.5 rounded-lg bg-[var(--cv-subtle)] hover:bg-[var(--cv-soft)] text-[var(--cv-ink)] border border-[var(--cv-border)] font-semibold inline-flex items-center gap-1"
                  >
                    <Play className="w-3.5 h-3.5 text-[#8B4F67] dark:text-[#D6BCCF]" /> Run Sample
                  </button>
                  <button
                    onClick={() => handleExecute('submit')}
                    disabled={running}
                    className="px-3.5 py-1.5 rounded-lg bg-[#8B4F67] hover:bg-[#3A004D] dark:hover:bg-[#9E7398] text-[#F2EAEF] font-semibold inline-flex items-center gap-1"
                  >
                    <Send className="w-3.5 h-3.5" /> {running ? 'Running...' : 'Submit All Tests'}
                  </button>
                </div>
              </div>
              <Editor
                height="360px"
                language={language}
                theme={isDark ? 'vs-dark' : 'light'}
                value={code}
                onChange={(val) => setCode(val || '')}
                options={{
                  minimap: { enabled: false },
                  fontSize: 13,
                  automaticLayout: true,
                  scrollBeyondLastLine: false,
                }}
              />
            </div>

            {execResult && (
              <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-xs space-y-3">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    {execResult.status === 'Accepted' ? (
                      <CheckCircle2 className="w-5 h-5 text-emerald-600" />
                    ) : (
                      <XCircle className="w-5 h-5 text-rose-600" />
                    )}
                    <span className="font-bold text-slate-900">{execResult.status}</span>
                    <span className="text-xs text-slate-500">
                      ({execResult.passed_count}/{execResult.total_count} passed • {execResult.runtime_ms} ms)
                    </span>
                  </div>
                </div>

                {execResult.compile_error && (
                  <pre className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-xs overflow-x-auto">
                    {execResult.compile_error}
                  </pre>
                )}

                {execResult.results?.length > 0 && (
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs">
                    {execResult.results.map((r) => (
                      <div
                        key={r.case_index}
                        className={`p-2.5 rounded-xl border ${
                          r.passed ? 'bg-emerald-50/70 border-emerald-200' : 'bg-rose-50/70 border-rose-200'
                        }`}
                      >
                        <div className="font-bold">
                          Case #{r.case_index} {r.hidden ? '(Hidden)' : ''} — {r.passed ? 'Passed' : 'Failed'} ({r.runtime_ms} ms)
                        </div>
                        {!r.hidden && (
                          <div className="font-mono text-[11px] text-slate-700 mt-1">
                            Exp: {JSON.stringify(r.expected)} | Got: {typeof r.actual === 'string' ? r.actual : JSON.stringify(r.actual)}
                          </div>
                        )}
                        {r.error && <div className="text-rose-700 mt-1">{r.error}</div>}
                      </div>
                    ))}
                  </div>
                )}

                {execResult.feedback && (
                  <div className="p-3.5 rounded-xl bg-indigo-50/60 border border-indigo-100 text-xs space-y-1">
                    <div className="font-bold text-indigo-900 flex items-center gap-1.5">
                      <Sparkles className="w-3.5 h-3.5" /> AI Code & Complexity Feedback
                    </div>
                    <div className="text-indigo-800">
                      Estimated Time: <strong>{execResult.feedback.estimated_time_complexity}</strong> | Space: <strong>{execResult.feedback.estimated_space_complexity}</strong>
                    </div>
                    {execResult.feedback.tips?.map((tip, i) => (
                      <div key={i} className="text-slate-700">• {tip}</div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
