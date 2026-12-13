import {
  BarChart3,
  BookOpen,
  Bot,
  Briefcase,
  Code2,
  GitBranch,
  Layers,
  LayoutDashboard,
  LogOut,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';

const NAV_ITEMS = [
  { id: 'dashboard', label: 'Overview', code: '00', icon: LayoutDashboard },
  { id: 'career', label: 'Career Intelligence', code: '01', icon: Briefcase },
  { id: 'skills', label: 'Skill Intelligence', code: '02', icon: GitBranch },
  { id: 'learning', label: 'Learning Roadmap', code: '03', icon: BookOpen },
  { id: 'interview', label: 'AI Interviewer', code: '04', icon: Bot },
  { id: 'proctoring', label: 'AI Proctoring', code: '05', icon: ShieldCheck },
  { id: 'coding', label: 'DSA Coding Arena', code: '06', icon: Code2 },
  { id: 'combined', label: 'Combined Interview', code: '07', icon: Layers },
  { id: 'analytics', label: 'Performance Analytics', code: '08', icon: BarChart3 },
];

export default function Sidebar({ activePage, onNavigate, profile, user, latestResume, skillCount, onLogout }) {
  return (
    <aside className="w-72 shrink-0 bg-white border-r border-slate-200 flex flex-col min-h-screen sticky top-0 h-screen">
      <div className="px-6 py-5 border-b border-slate-200">
        <div className="flex items-center gap-2.5">
          <div className="h-9 w-9 rounded-xl bg-gradient-to-br from-blue-600 to-violet-600 flex items-center justify-center text-white shadow-sm">
            <Sparkles className="w-5 h-5" />
          </div>
          <div>
            <h1 className="text-lg font-bold tracking-tight bg-gradient-to-r from-blue-600 to-violet-600 bg-clip-text text-transparent">
              CareerVision
            </h1>
            <p className="text-[11px] font-medium text-slate-500">Career & Technical Intelligence</p>
          </div>
        </div>
      </div>

      <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const active = activePage === item.id;
          return (
            <button
              key={item.id}
              onClick={() => onNavigate(item.id)}
              className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium transition-all ${
                active
                  ? 'bg-indigo-50 text-indigo-700 shadow-xs ring-1 ring-indigo-200/70'
                  : 'text-slate-600 hover:bg-slate-50 hover:text-slate-900'
              }`}
            >
              <Icon className={`w-4 h-4 shrink-0 ${active ? 'text-indigo-600' : 'text-slate-400'}`} />
              <span className="flex-1 text-left truncate">{item.label}</span>
              <span
                className={`text-[10px] font-semibold px-1.5 py-0.5 rounded-md ${
                  active ? 'bg-indigo-100 text-indigo-700' : 'bg-slate-100 text-slate-400'
                }`}
              >
                {item.code}
              </span>
            </button>
          );
        })}
      </nav>

      <div className="p-4 border-t border-slate-200 bg-slate-50/70 space-y-2.5">
        <div>
          <div className="text-xs font-semibold text-slate-800 truncate">{profile?.full_name || user?.full_name}</div>
          <div className="text-[11px] text-slate-500 truncate">{user?.email}</div>
        </div>
        <div className="flex items-center justify-between text-[11px]">
          <span className="px-2 py-0.5 rounded-full bg-blue-50 text-blue-700 border border-blue-200 font-medium">
            {skillCount} skills
          </span>
          <span className="text-slate-500 truncate max-w-[130px]">
            {latestResume ? latestResume.filename : 'No resume yet'}
          </span>
        </div>
        <button
          onClick={onLogout}
          className="w-full py-1.5 px-3 rounded-lg border border-slate-200 bg-white hover:bg-slate-100 text-xs font-semibold text-slate-700 inline-flex items-center justify-center gap-1.5 transition"
        >
          <LogOut className="w-3.5 h-3.5" /> Sign Out
        </button>
      </div>
    </aside>
  );
}
