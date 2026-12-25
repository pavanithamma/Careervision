import { useMemo, useState } from 'react';
import { Bell, ChevronDown, LogOut, Menu, Search, Settings, User } from 'lucide-react';
import { ThemePillToggle } from './ui/GlassUI';

const PAGE_TITLES = {
  dashboard: 'Overview',
  profile: 'My Profile',
  resume: 'Resume Analysis',
  interview: 'AI Interview',
  analytics: 'Performance Analytics',
  career: 'Career Recommendations',
  skills: 'Learning & Skills',
  learning: 'Learning & Skills',
  coding: 'DSA Coding Arena',
  proctoring: 'Proctoring Exam',
  combined: 'Combined Interview',
  settings: 'Settings',
  admin_overview: 'Overview & Telemetry',
  admin_accounts: 'Registered Accounts',
  admin_database: 'Database & Backups',
  admin_banks: 'Question Banks',
  admin_proctoring: 'Proctoring Audit',
};

const SEARCH_INDEX = [
  { id: 'dashboard', label: 'Overview', keywords: 'dashboard home summary progress' },
  { id: 'profile', label: 'My Profile', keywords: 'education degree interests completion' },
  { id: 'resume', label: 'Resume Analysis', keywords: 'upload pdf docx resume score skills' },
  { id: 'interview', label: 'AI Interview', keywords: 'voice bot practice technical hr' },
  { id: 'analytics', label: 'Performance Analytics', keywords: 'charts trends pdf report' },
  { id: 'career', label: 'Career Recommendations', keywords: 'roles match fit comparison' },
  { id: 'skills', label: 'Learning & Skills', keywords: 'quiz knowledge graph roadmap goals' },
  { id: 'coding', label: 'DSA Coding Arena', keywords: 'python java monaco algorithm' },
  { id: 'proctoring', label: 'Proctoring Exam', keywords: 'fullscreen webcam assessment' },
  { id: 'settings', label: 'Settings', keywords: 'preferences target role account' },
];

export default function TopNavbar({
  activePage = 'dashboard',
  user,
  profile,
  recentActivity = [],
  onNavigate,
  onLogout,
  onOpenMobileMenu,
}) {
  const [query, setQuery] = useState('');
  const [searchFocused, setSearchFocused] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);

  const isAdmin = user?.role === 'admin';
  const fullName = profile?.full_name || user?.full_name || 'Student';
  const initials =
    fullName
      .split(/\s+/)
      .slice(0, 2)
      .map((p) => p[0]?.toUpperCase() || '')
      .join('') || 'CV';

  const pageTitle = PAGE_TITLES[activePage] || 'Overview';

  const searchResults = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q || isAdmin) return [];
    return SEARCH_INDEX.filter(
      (item) => item.label.toLowerCase().includes(q) || item.keywords.includes(q)
    ).slice(0, 5);
  }, [query, isAdmin]);

  return (
    <header className="sticky top-0 lg:top-4 z-20 lg:mx-4 mb-2 glass-navbar lg:rounded-full px-4 sm:px-6 py-2.5 flex items-center justify-between gap-4">
      {/* Left: Mobile drawer + Breadcrumb & Title */}
      <div className="flex items-center gap-3 min-w-0">
        {onOpenMobileMenu && (
          <button
            type="button"
            onClick={onOpenMobileMenu}
            aria-label="Open navigation menu"
            className="lg:hidden h-9 w-9 rounded-full glass-card flex items-center justify-center text-[var(--cv-ink)]"
          >
            <Menu className="w-4 h-4" />
          </button>
        )}
        <div className="min-w-0">
          <div className="text-[11px] font-medium text-[var(--cv-muted)] truncate">
            CareerVision <span className="mx-1 text-[var(--cv-accent)]">/</span> {pageTitle}
          </div>
          <h2 className="text-sm sm:text-base font-bold text-[var(--cv-ink)] truncate">{pageTitle}</h2>
        </div>
      </div>

      {/* Center: Spotlight-style Frosted Pill Search Bar */}
      {!isAdmin && (
        <div className="relative flex-1 max-w-sm hidden md:block">
          <Search className="w-4 h-4 text-[var(--cv-accent)] absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none z-10" />
          <input
            type="search"
            value={query}
            onFocus={() => setSearchFocused(true)}
            onBlur={() => setTimeout(() => setSearchFocused(false), 160)}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search modules, skills, roles..."
            aria-label="Search CareerVision"
            className="w-full pl-9 pr-4 py-2 rounded-full cv-spotlight-pill text-xs font-medium"
          />
          {searchFocused && searchResults.length > 0 && (
            <div className="absolute left-0 right-0 mt-2 glass-dropdown p-1.5 z-30 space-y-0.5">
              {searchResults.map((r) => (
                <button
                  key={r.id}
                  type="button"
                  onMouseDown={() => {
                    onNavigate(r.id);
                    setQuery('');
                  }}
                  className="w-full text-left px-3 py-2 rounded-xl text-xs font-medium text-[var(--cv-ink)] hover:bg-[var(--cv-soft)] transition"
                >
                  {r.label}
                </button>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Right: Theme Pill + Notifications + User Avatar Dropdown */}
      <div className="flex items-center gap-2.5 shrink-0 relative">
        <ThemePillToggle className="hidden sm:inline-flex" />

        <div className="relative">
          <button
            type="button"
            aria-label="Notifications"
            onClick={() => {
              setNotifOpen((o) => !o);
              setProfileOpen(false);
            }}
            className="h-9 w-9 rounded-full glass-card flex items-center justify-center text-[var(--cv-ink)] relative transition hover:scale-[1.03]"
          >
            <Bell className="w-4 h-4" />
            {recentActivity.length > 0 && (
              <span className="absolute top-1.5 right-1.5 h-2 w-2 rounded-full bg-[var(--cv-accent)]" />
            )}
          </button>

          {notifOpen && (
            <div className="absolute right-0 mt-2 w-80 glass-dropdown p-4 z-30 space-y-2.5 cv-page-enter">
              <div className="flex items-center justify-between border-b border-[var(--cv-border)] pb-2">
                <span className="text-xs font-bold text-[var(--cv-ink)]">Notifications</span>
                <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-[var(--cv-soft)] text-[var(--cv-accent)]">
                  {recentActivity.length} updates
                </span>
              </div>
              <div className="max-h-60 overflow-y-auto space-y-2">
                {recentActivity.length > 0 ? (
                  recentActivity.slice(0, 6).map((act, idx) => (
                    <div key={idx} className="p-2.5 rounded-xl bg-[var(--cv-subtle)] border border-[var(--cv-border)] text-[11px]">
                      <div className="font-semibold text-[var(--cv-ink)]">{act.action}</div>
                      <div className="text-[var(--cv-muted)] mt-0.5">{act.details}</div>
                    </div>
                  ))
                ) : (
                  <p className="text-xs text-[var(--cv-muted)] py-2">No activity notifications yet.</p>
                )}
              </div>
            </div>
          )}
        </div>

        <div className="relative">
          <button
            type="button"
            onClick={() => {
              setProfileOpen((o) => !o);
              setNotifOpen(false);
            }}
            className="h-9 pl-1.5 pr-3 rounded-full glass-card flex items-center gap-2 transition hover:scale-[1.02]"
          >
            <span className="h-6 w-6 rounded-full bg-gradient-to-br from-[#6344F5] to-[#8B5CF6] text-white text-[11px] font-bold flex items-center justify-center">
              {initials}
            </span>
            <span className="text-xs font-semibold text-[var(--cv-ink)] max-w-[120px] truncate hidden sm:inline">
              {fullName}
            </span>
            <ChevronDown className="w-3.5 h-3.5 text-[var(--cv-muted)]" />
          </button>

          {profileOpen && (
            <div className="absolute right-0 mt-2 w-52 glass-dropdown p-2 z-30 space-y-1 cv-page-enter">
              <div className="px-3 py-2 border-b border-[var(--cv-border)]">
                <div className="text-xs font-bold text-[var(--cv-ink)] truncate">{fullName}</div>
                <div className="text-[11px] text-[var(--cv-muted)] truncate">{user?.email}</div>
              </div>
              {!isAdmin && (
                <>
                  <button
                    type="button"
                    onClick={() => {
                      onNavigate('profile');
                      setProfileOpen(false);
                    }}
                    className="w-full text-left px-3 py-2 rounded-xl text-xs font-medium text-[var(--cv-ink)] hover:bg-[var(--cv-soft)] inline-flex items-center gap-2"
                  >
                    <User className="w-3.5 h-3.5 text-[var(--cv-accent)]" /> My Profile
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      onNavigate('settings');
                      setProfileOpen(false);
                    }}
                    className="w-full text-left px-3 py-2 rounded-xl text-xs font-medium text-[var(--cv-ink)] hover:bg-[var(--cv-soft)] inline-flex items-center gap-2"
                  >
                    <Settings className="w-3.5 h-3.5 text-[var(--cv-accent)]" /> Settings
                  </button>
                </>
              )}
              <button
                type="button"
                onClick={onLogout}
                className="w-full text-left px-3 py-2 rounded-xl text-xs font-medium text-[var(--cv-ink)] hover:bg-[var(--cv-soft)] inline-flex items-center gap-2"
              >
                <LogOut className="w-3.5 h-3.5 text-[var(--cv-accent)]" /> Logout
              </button>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
