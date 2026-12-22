import {
  Activity,
  BarChart3,
  BookOpen,
  Bot,
  Briefcase,
  Code2,
  Database,
  FilePlus2,
  FileText,
  Layers,
  LayoutDashboard,
  LogOut,
  Moon,
  Settings,
  ShieldAlert,
  ShieldCheck,
  Sun,
  User,
  Users,
  X,
} from 'lucide-react';
import { useTheme } from '../context/ThemeContext';
import { BrandMark } from './ui/GlassUI';

const STUDENT_ITEMS = [
  { id: 'dashboard', label: 'Overview', icon: LayoutDashboard },
  { id: 'profile', label: 'My Profile', icon: User },
  { id: 'resume', label: 'Resume Analysis', icon: FileText },
  { id: 'interview', label: 'AI Interview', icon: Bot },
  { id: 'analytics', label: 'Performance Analytics', icon: BarChart3 },
  { id: 'career', label: 'Career Recommendations', icon: Briefcase },
  { id: 'skills', label: 'Learning & Skills', icon: BookOpen },
  { id: 'settings', label: 'Settings', icon: Settings },
];

const LAB_ITEMS = [
  { id: 'coding', label: 'DSA Coding Arena', icon: Code2 },
  { id: 'proctoring', label: 'Proctoring Exam', icon: ShieldCheck },
  { id: 'combined', label: 'Combined Interview', icon: Layers },
];

const ADMIN_ITEMS = [
  { id: 'admin_overview', label: 'Overview & Telemetry', icon: Activity },
  { id: 'admin_accounts', label: 'Registered Accounts', icon: Users },
  { id: 'admin_database', label: 'Database & Backups', icon: Database },
  { id: 'admin_banks', label: 'Question Banks', icon: FilePlus2 },
  { id: 'admin_proctoring', label: 'Proctoring Audit', icon: ShieldAlert },
];

export default function Sidebar({
  activePage,
  onNavigate,
  profile,
  user,
  onLogout,
  mobileOpen = false,
  onCloseMobile,
}) {
  const { isDark, toggleTheme } = useTheme();
  const isAdmin = user?.role === 'admin';
  const fullName = profile?.full_name || user?.full_name || 'Student';
  const initials =
    fullName
      .split(/\s+/)
      .slice(0, 2)
      .map((p) => p[0]?.toUpperCase() || '')
      .join('') || 'CV';

  const isItemActive = (id) => {
    if (id === 'skills' && (activePage === 'skills' || activePage === 'learning')) return true;
    return activePage === id;
  };

  const handleSelect = (id) => {
    onNavigate(id);
    if (onCloseMobile) onCloseMobile();
  };

  const renderNavItem = (item) => {
    const Icon = item.icon;
    const active = isItemActive(item.id);
    return (
      <button
        key={item.id}
        onClick={() => handleSelect(item.id)}
        className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm transition-all duration-150 ${
          active
            ? 'bg-[var(--cv-soft)] text-[var(--cv-ink)] font-semibold border border-[var(--cv-border)]'
            : 'text-[var(--cv-muted)] font-medium hover:bg-[var(--cv-soft)] hover:text-[var(--cv-ink)]'
        }`}
      >
        <Icon className={`w-4 h-4 shrink-0 ${active ? 'text-[var(--cv-ink)]' : 'text-[#9E7398]'}`} />
        <span className="flex-1 text-left truncate">{item.label}</span>
      </button>
    );
  };

  return (
    <>
      {mobileOpen && (
        <div
          onClick={onCloseMobile}
          className="fixed inset-0 z-30 bg-[#17041E]/35 backdrop-blur-xs lg:hidden"
        />
      )}

      <aside
        className={`fixed lg:sticky top-0 lg:top-4 left-0 z-40 w-68 shrink-0 glass-sidebar lg:rounded-2xl lg:m-4 lg:h-[calc(100vh-2rem)] h-screen flex flex-col transition-transform duration-200 ${
          mobileOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'
        }`}
      >
        {/* Branding + Theme Switcher */}
        <div className="px-5 py-5 border-b border-[var(--cv-border)] flex items-center justify-between gap-2">
          <div className="flex items-center gap-3 min-w-0">
            <BrandMark size={36} />
            <div className="min-w-0">
              <h1 className="text-base font-bold tracking-tight text-[var(--cv-ink)] truncate">CareerVision</h1>
              <p className="text-[11px] font-medium text-[var(--cv-muted)] truncate">AI Career Development</p>
            </div>
          </div>
          <div className="flex items-center gap-1.5">
            <button
              type="button"
              onClick={toggleTheme}
              title={isDark ? 'Switch to Matte Light Mode' : 'Switch to Matte Dark Mode'}
              className="h-8 w-8 rounded-xl glass-card flex items-center justify-center text-[var(--cv-ink)] hover:scale-105 transition"
            >
              {isDark ? <Sun className="w-4 h-4 text-[#D6BCCF]" /> : <Moon className="w-4 h-4 text-[#3A004D]" />}
            </button>
            {onCloseMobile && (
              <button
                type="button"
                onClick={onCloseMobile}
                aria-label="Close navigation menu"
                className="lg:hidden h-8 w-8 rounded-lg hover:bg-[var(--cv-soft)] flex items-center justify-center text-[var(--cv-muted)]"
              >
                <X className="w-4 h-4" />
              </button>
            )}
          </div>
        </div>

        {/* Navigation */}
        <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto" aria-label="Sidebar Navigation">
          {(isAdmin ? ADMIN_ITEMS : STUDENT_ITEMS).map(renderNavItem)}

          {!isAdmin && (
            <div className="pt-4 mt-4 border-t border-[var(--cv-border)] space-y-1">
              <div className="px-3.5 pb-1 text-[10px] font-semibold uppercase tracking-wider text-[var(--cv-muted)]">
                Technical Labs
              </div>
              {LAB_ITEMS.map(renderNavItem)}
            </div>
          )}
        </nav>

        {/* Bottom Profile, Theme & Logout */}
        <div className="p-4 border-t border-[var(--cv-border)] bg-[var(--cv-subtle)] lg:rounded-b-2xl space-y-3">
          <div className="flex items-center gap-2.5 min-w-0">
            <span className="h-9 w-9 rounded-xl bg-gradient-to-br from-[#3A004D] to-[#8B4F67] text-[#F2EAEF] text-xs font-bold flex items-center justify-center shrink-0">
              {initials}
            </span>
            <div className="min-w-0">
              <div className="text-xs font-semibold text-[var(--cv-ink)] truncate">{fullName}</div>
              <div className="text-[11px] text-[var(--cv-muted)] truncate">{user?.email}</div>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-2">
            <button
              type="button"
              onClick={toggleTheme}
              className="py-2 px-2.5 rounded-xl bg-[var(--cv-glass-bg)] hover:bg-[var(--cv-soft)] border border-[var(--cv-border)] text-xs font-semibold text-[var(--cv-ink)] inline-flex items-center justify-center gap-1.5 transition"
            >
              {isDark ? <Sun className="w-3.5 h-3.5 text-[#D6BCCF]" /> : <Moon className="w-3.5 h-3.5 text-[#3A004D]" />}
              {isDark ? 'Light' : 'Dark'}
            </button>
            <button
              type="button"
              onClick={onLogout}
              className="py-2 px-2.5 rounded-xl bg-[var(--cv-glass-bg)] hover:bg-[var(--cv-soft)] border border-[var(--cv-border)] text-xs font-semibold text-[var(--cv-ink)] inline-flex items-center justify-center gap-1.5 transition"
            >
              <LogOut className="w-3.5 h-3.5" /> Logout
            </button>
          </div>
        </div>
      </aside>
    </>
  );
}
