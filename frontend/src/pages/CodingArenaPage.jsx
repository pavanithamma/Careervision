import { useEffect, useState } from 'react';
import Editor from '@monaco-editor/react';
import { CheckCircle2, Code2, Play, Send, Sparkles, XCircle } from 'lucide-react';
import { api } from '../api';

export default function CodingArenaPage({ onRefresh, assessmentMode = false, onSubmitted }) {
  const [problems, setProblems] = useState([]);
  const [submissions, setSubmissions] = useState([]);
  const [selectedId, setSelectedId] = useState('');
  const [language, setLanguage] = useState('python');
  const [code, setCode] = useState('');
  const [running, setRunning] = useState(false);
  const [execResult, setExecResult] = useState(null);

  const [recommendedId, setRecommendedId] = useState('');

  const loadProblems = async () => {
    const res = await api.getDsaProblems();
    const list = res.problems || [];
    setProblems(list);
    setSubmissions(res.submissions || []);
    setRecommendedId(res.recommended_problem_id || '');
    if (list.length && !selectedId) {
      const initial = list.find((p) => p.id === res.recommended_problem_id) || list[0];
      setSelectedId(initial.id);
      setCode(initial.starter_code.python || '');
    }
  };

  useEffect(() => {
    loadProblems();
  }, []);

  const currentProblem = problems.find((p) => p.id === selectedId);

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
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-3">
        <div>
          <span className="text-xs font-bold uppercase tracking-wider text-indigo-600">Module 06</span>
          <h2 className="text-2xl font-bold text-slate-900">LeetCode-Style DSA Coding Arena</h2>
          <p className="text-sm text-slate-500">
            Monaco Editor with Python 3 and Java execution, automated visible/hidden test cases, and AI complexity feedback.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <select
            value={selectedId}
            onChange={(e) => handleSelectProblem(e.target.value)}
            className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm font-medium"
          >
            {problems.map((p) => (
              <option key={p.id} value={p.id}>
                {p.solved ? '✓ ' : p.id === recommendedId ? '★ Next: ' : ''}[{p.difficulty}] {p.title} ({p.category})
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

      {currentProblem && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          {/* Left: Problem Prompt & Submission History */}
          <div className="lg:col-span-5 bg-white rounded-2xl border border-slate-200 p-6 shadow-xs space-y-4 max-h-[680px] overflow-y-auto">
            <div className="flex items-center justify-between">
              <h3 className="text-lg font-bold text-slate-900">{currentProblem.title}</h3>
              <span
                className={`px-2.5 py-0.5 rounded-full text-xs font-bold ${
                  currentProblem.difficulty === 'Easy'
                    ? 'bg-emerald-50 text-emerald-700'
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
              <div className="px-4 py-2.5 bg-slate-900 text-slate-200 flex items-center justify-between text-xs">
                <span className="inline-flex items-center gap-1.5 font-semibold">
                  <Code2 className="w-4 h-4 text-indigo-400" /> Monaco Editor ({language === 'python' ? 'Python 3' : 'Java'})
                </span>
                <div className="flex gap-2">
                  <button
                    onClick={() => handleExecute('run')}
                    disabled={running}
                    className="px-3 py-1.5 rounded-lg bg-slate-700 hover:bg-slate-600 text-white font-semibold inline-flex items-center gap-1"
                  >
                    <Play className="w-3.5 h-3.5" /> Run Sample
                  </button>
                  <button
                    onClick={() => handleExecute('submit')}
                    disabled={running}
                    className="px-3.5 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold inline-flex items-center gap-1"
                  >
                    <Send className="w-3.5 h-3.5" /> {running ? 'Running...' : 'Submit All Tests'}
                  </button>
                </div>
              </div>
              <Editor
                height="360px"
                language={language}
                theme="vs-dark"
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
