import { useEffect, useState } from 'react';
import { CalendarDays, CheckCircle2, Circle, Sparkles } from 'lucide-react';
import { api } from '../api';

export default function LearningIntelligencePage({ data, onNavigate }) {
  const { roles, profile } = data;
  const [roleId, setRoleId] = useState(
    roles?.find((r) => r.title === profile?.target_role)?.id || roles?.[0]?.id || 'ml_engineer'
  );
  const [roadmapData, setRoadmapData] = useState(null);

  const loadRoadmap = async (rid) => {
    const res = await api.getRoadmap(rid);
    setRoadmapData(res);
  };

  useEffect(() => {
    loadRoadmap(roleId);
  }, [roleId]);

  const handleToggle = async (itemTitle, currentDone) => {
    await api.toggleRoadmapItem(roleId, itemTitle, !currentDone);
    await loadRoadmap(roleId);
  };

  const rm = roadmapData?.roadmap;

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <span className="text-xs font-bold uppercase tracking-wider text-indigo-600">Module 03</span>
          <h2 className="text-2xl font-bold text-slate-900">Personalized Learning Intelligence</h2>
          <p className="text-sm text-slate-500">
            Staged courses, hands-on projects, certifications, and a 4-week study plan prioritized around missing skills.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <select
            value={roleId}
            onChange={(e) => setRoleId(e.target.value)}
            className="rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-sm font-medium"
          >
            {(roles || []).map((r) => (
              <option key={r.id} value={r.id}>
                {r.title}
              </option>
            ))}
          </select>
          <button
            onClick={() => onNavigate('skills')}
            className="px-3.5 py-2 rounded-xl bg-indigo-50 text-indigo-700 border border-indigo-200 text-xs font-semibold hover:bg-indigo-100"
          >
            Reassess Skills
          </button>
        </div>
      </div>

      {/* 4-Week Study Plan */}
      {rm?.weekly_plan?.length > 0 && (
        <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-xs">
          <div className="flex items-center gap-2 mb-4">
            <CalendarDays className="w-5 h-5 text-indigo-600" />
            <h3 className="font-bold text-slate-900">Suggested 4-Week Execution Plan</h3>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-3">
            {rm.weekly_plan.map((wk) => (
              <div key={wk.week} className="p-4 rounded-xl bg-indigo-50/50 border border-indigo-100 space-y-2">
                <div className="text-xs font-bold uppercase text-indigo-700">{wk.week}</div>
                <div className="text-xs font-semibold text-slate-700">Focus: {wk.focus}</div>
                <ul className="text-xs text-slate-600 space-y-1 list-disc pl-4">
                  {wk.tasks.map((t, i) => (
                    <li key={i}>{t}</li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Stages */}
      {[
        { key: 'beginner', title: 'Stage 1 · Beginner Foundations', sub: 'Core fundamentals & tooling' },
        { key: 'intermediate', title: 'Stage 2 · Intermediate Applied Practice', sub: 'Framework depth & portfolio projects' },
        { key: 'advanced', title: 'Stage 3 · Advanced & Certifications', sub: 'Production MLOps, architecture & credentials' },
      ].map((st) => (
        <div key={st.key} className="bg-white rounded-2xl border border-slate-200 p-6 shadow-xs space-y-3">
          <div>
            <h3 className="font-bold text-slate-900">{st.title}</h3>
            <p className="text-xs text-slate-500">{st.sub}</p>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {(rm?.[st.key] || []).map((item) => (
              <div
                key={item.title}
                onClick={() => handleToggle(item.title, item.completed)}
                className={`p-4 rounded-xl border cursor-pointer transition flex items-start gap-3 ${
                  item.completed ? 'bg-emerald-50/60 border-emerald-200' : 'bg-slate-50/70 border-slate-200 hover:border-indigo-300'
                }`}
              >
                {item.completed ? (
                  <CheckCircle2 className="w-5 h-5 text-emerald-600 shrink-0 mt-0.5" />
                ) : (
                  <Circle className="w-5 h-5 text-slate-400 shrink-0 mt-0.5" />
                )}
                <div className="flex-1 min-w-0">
                  <div className="flex items-center justify-between gap-2">
                    <span className={`text-sm font-semibold ${item.completed ? 'line-through text-slate-500' : 'text-slate-900'}`}>
                      {item.title}
                    </span>
                    <span className="text-[10px] font-bold uppercase px-2 py-0.5 rounded bg-white border border-slate-200 text-slate-600 shrink-0">
                      {item.type}
                    </span>
                  </div>
                  <div className="flex flex-wrap gap-1 mt-2">
                    {(item.missing_targets?.length ? item.missing_targets : item.skills).map((sk) => (
                      <span
                        key={sk}
                        className={`px-2 py-0.5 rounded-full text-[11px] font-medium ${
                          item.missing_targets?.includes(sk)
                            ? 'bg-violet-50 text-violet-700 border border-violet-200'
                            : 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                        }`}
                      >
                        {sk}
                      </span>
                    ))}
                  </div>
                  {item.prerequisites?.length > 0 && (
                    <div className="text-[11px] text-slate-500 mt-1.5">
                      Prerequisites:{' '}
                      {item.prerequisites.map((pr, idx) => (
                        <span key={pr.skill} className={pr.met ? 'text-emerald-700 font-medium' : 'text-amber-700 font-medium'}>
                          {pr.skill}
                          {pr.met ? ' ✓' : ' (learn first)'}
                          {idx < item.prerequisites.length - 1 ? ', ' : ''}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      ))}

      <div className="flex items-center gap-2 text-xs text-slate-500">
        <Sparkles className="w-4 h-4 text-indigo-600" />
        <span>Click any learning item to toggle completion and persist progress to SQLite.</span>
      </div>
    </div>
  );
}
