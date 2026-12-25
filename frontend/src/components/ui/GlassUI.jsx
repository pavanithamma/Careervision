import { Moon, Sun, X } from 'lucide-react';
import { useTheme } from '../../context/ThemeContext';

export function BrandMark({ size = 36 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 40 40" fill="none" className="shrink-0" aria-hidden="true">
      <defs>
        <linearGradient id="cvVioletBrand" x1="2" y1="2" x2="38" y2="38" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#6344F5" />
          <stop offset="100%" stopColor="#8B5CF6" />
        </linearGradient>
      </defs>
      <rect x="2" y="2" width="36" height="36" rx="12" fill="url(#cvVioletBrand)" />
      <rect x="4" y="4" width="32" height="32" rx="10" stroke="#FFFFFF" strokeOpacity="0.28" strokeWidth="1" />
      <path
        d="M24.2 14.3A7.2 7.2 0 1 0 24.2 25.7"
        stroke="#FFFFFF"
        strokeWidth="3.2"
        strokeLinecap="round"
      />
      <path
        d="M27.5 11.5L28.6 14.1L31.2 15.2L28.6 16.3L27.5 18.9L26.4 16.3L23.8 15.2L26.4 14.1Z"
        fill="#FFFFFF"
      />
    </svg>
  );
}

export function ThemePillToggle({ className = '' }) {
  const { isDark, setTheme } = useTheme();
  return (
    <div
      className={`inline-flex items-center p-1 rounded-full glass-card !rounded-full gap-1 ${className}`}
      role="group"
      aria-label="Theme mode switcher"
    >
      <button
        type="button"
        onClick={() => setTheme('light')}
        title="Light Mode"
        aria-label="Light Mode"
        className={`h-7 w-7 rounded-full flex items-center justify-center transition-all duration-200 ${
          !isDark
            ? 'bg-gradient-to-br from-[#6344F5] to-[#8B5CF6] text-white shadow-sm scale-105'
            : 'text-[var(--cv-muted)] hover:text-[var(--cv-ink)]'
        }`}
      >
        <Sun className="w-3.5 h-3.5" />
      </button>
      <button
        type="button"
        onClick={() => setTheme('dark')}
        title="Dark Mode"
        aria-label="Dark Mode"
        className={`h-7 w-7 rounded-full flex items-center justify-center transition-all duration-200 ${
          isDark
            ? 'bg-gradient-to-br from-[#6344F5] to-[#8B5CF6] text-white shadow-sm scale-105'
            : 'text-[var(--cv-muted)] hover:text-[var(--cv-ink)]'
        }`}
      >
        <Moon className="w-3.5 h-3.5" />
      </button>
    </div>
  );
}

export function GlassCard({ children, className = '', interactive = false }) {
  return (
    <div className={`glass-card ${interactive ? 'glass-card-interactive' : ''} ${className}`}>
      {children}
    </div>
  );
}

export function GlassPanel({ children, className = '' }) {
  return <div className={`glass-sage ${className}`}>{children}</div>;
}

export function SectionHeader({ eyebrow, title, subtitle, action }) {
  return (
    <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
      <div>
        {eyebrow && (
          <span className="text-[11px] font-bold uppercase tracking-wider text-[var(--cv-accent)]">
            {eyebrow}
          </span>
        )}
        <h2 className="text-2xl font-bold tracking-tight text-[var(--cv-ink)] mt-0.5">{title}</h2>
        {subtitle && <p className="text-sm text-[var(--cv-muted)] mt-1">{subtitle}</p>}
      </div>
      {action && <div className="shrink-0">{action}</div>}
    </div>
  );
}

export function StatCard({ label, value, icon: Icon, description, actionLabel, onAction }) {
  return (
    <GlassCard interactive className="p-5 flex flex-col justify-between gap-3">
      <div>
        <div className="flex items-center justify-between text-xs font-semibold uppercase tracking-wider text-[var(--cv-muted)]">
          <span>{label}</span>
          {Icon && (
            <span className="h-8 w-8 rounded-xl bg-[var(--cv-soft)] border border-[var(--cv-border)] flex items-center justify-center text-[var(--cv-accent)]">
              <Icon className="w-4 h-4" />
            </span>
          )}
        </div>
        <div className="text-2xl sm:text-3xl font-bold text-[var(--cv-ink)] mt-2 truncate">{value}</div>
        {description && <p className="text-xs text-[var(--cv-muted)] mt-1 truncate">{description}</p>}
      </div>
      {actionLabel && onAction && (
        <button
          type="button"
          onClick={onAction}
          className="text-left text-xs font-semibold text-[var(--cv-accent)] hover:opacity-80 transition"
        >
          {actionLabel} →
        </button>
      )}
    </GlassCard>
  );
}

export function ProgressCard({ label, value, percentage, icon: Icon, description }) {
  const clamped = Math.max(0, Math.min(100, Number(percentage) || 0));
  return (
    <GlassCard interactive className="p-5 flex flex-col justify-between gap-3">
      <div>
        <div className="flex items-center justify-between text-xs font-semibold uppercase tracking-wider text-[var(--cv-muted)]">
          <span>{label}</span>
          {Icon && (
            <span className="h-8 w-8 rounded-xl bg-[var(--cv-soft)] border border-[var(--cv-border)] flex items-center justify-center text-[var(--cv-accent)]">
              <Icon className="w-4 h-4" />
            </span>
          )}
        </div>
        <div className="text-2xl sm:text-3xl font-bold text-[var(--cv-ink)] mt-2">{value}</div>
      </div>
      <div>
        <div className="h-2 w-full rounded-full bg-[var(--cv-soft)] overflow-hidden">
          <div
            className="h-full rounded-full bg-gradient-to-r from-[#6344F5] to-[#8B5CF6] transition-all duration-700 ease-out"
            style={{ width: `${clamped}%` }}
          />
        </div>
        {description && <p className="text-xs text-[var(--cv-muted)] mt-1.5 truncate">{description}</p>}
      </div>
    </GlassCard>
  );
}

export function PrimaryButton({ children, className = '', ...props }) {
  return (
    <button
      {...props}
      className={`px-5 py-2.5 rounded-full bg-gradient-to-r from-[#6344F5] via-[#754DFB] to-[#8B5CF6] hover:brightness-105 hover:-translate-y-0.5 text-white text-sm font-semibold transition-all duration-200 disabled:opacity-55 disabled:translate-y-0 inline-flex items-center justify-center gap-2 border border-white/25 shadow-[0_10px_24px_-10px_rgba(99,68,245,0.65)] ${className}`}
    >
      {children}
    </button>
  );
}

export function SecondaryButton({ children, className = '', ...props }) {
  return (
    <button
      {...props}
      className={`px-5 py-2.5 rounded-full bg-[var(--cv-input-bg)] hover:bg-[var(--cv-soft)] border border-[var(--cv-border)] text-[var(--cv-ink)] text-sm font-semibold transition-all duration-200 hover:-translate-y-0.5 disabled:opacity-55 inline-flex items-center justify-center gap-2 backdrop-blur-md shadow-xs ${className}`}
    >
      {children}
    </button>
  );
}

export function GlassInput({ label, id, className = '', ...props }) {
  return (
    <div>
      {label && (
        <label htmlFor={id} className="block text-xs font-semibold text-[var(--cv-ink)] mb-1.5">
          {label}
        </label>
      )}
      <input
        id={id}
        {...props}
        className={`w-full rounded-full border border-[var(--cv-border)] px-4 py-2.5 text-sm ${className}`}
      />
    </div>
  );
}

export function GlassModal({ open, onClose, title, children }) {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 bg-[#0D0B1A]/35 backdrop-blur-md flex items-center justify-center p-4">
      <div className="w-full max-w-lg glass-dropdown p-6 space-y-4 cv-page-enter">
        <div className="flex items-center justify-between border-b border-[var(--cv-border)] pb-3">
          <h3 className="text-base font-bold text-[var(--cv-ink)]">{title}</h3>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close modal"
            className="h-8 w-8 rounded-full hover:bg-[var(--cv-soft)] flex items-center justify-center text-[var(--cv-muted)]"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
        {children}
      </div>
    </div>
  );
}

export function RecommendationCard({ role, index, onSelect }) {
  return (
    <GlassCard interactive className="p-5 space-y-3">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="flex items-center gap-2 flex-wrap">
            {typeof index === 'number' && (
              <span className="px-2.5 py-0.5 rounded-full bg-gradient-to-r from-[#6344F5] to-[#8B5CF6] text-white text-[11px] font-semibold">
                #{index + 1}
              </span>
            )}
            <h4 className="text-base font-bold text-[var(--cv-ink)] truncate">{role.title}</h4>
          </div>
          <p className="text-xs text-[var(--cv-muted)] mt-0.5">{role.domain}</p>
        </div>
        <div className="text-right shrink-0">
          <div className="text-xl font-bold text-[var(--cv-accent)]">{role.match_score}%</div>
          <div className="text-[10px] font-medium text-[var(--cv-muted)]">Fit Score</div>
        </div>
      </div>
      <div className="h-1.5 w-full rounded-full bg-[var(--cv-soft)] overflow-hidden">
        <div
          className="h-full rounded-full bg-gradient-to-r from-[#6344F5] to-[#8B5CF6] transition-all duration-700"
          style={{ width: `${Math.min(100, role.match_score || 0)}%` }}
        />
      </div>
      {role.explanation && <p className="text-xs text-[var(--cv-muted)] line-clamp-2">{role.explanation}</p>}
      {onSelect && (
        <button
          type="button"
          onClick={() => onSelect(role)}
          className="text-xs font-semibold text-[var(--cv-accent)] hover:opacity-80 transition"
        >
          View Breakdown →
        </button>
      )}
    </GlassCard>
  );
}

export function EmptyState({ icon: Icon, title, description, action }) {
  return (
    <GlassPanel className="p-8 text-center flex flex-col items-center justify-center gap-2.5">
      {Icon && (
        <div className="h-11 w-11 rounded-2xl bg-[var(--cv-soft)] border border-[var(--cv-border)] flex items-center justify-center text-[var(--cv-accent)] shadow-xs">
          <Icon className="w-5 h-5" />
        </div>
      )}
      <h4 className="text-sm font-semibold text-[var(--cv-ink)]">{title}</h4>
      {description && <p className="text-xs text-[var(--cv-muted)] max-w-md">{description}</p>}
      {action && <div className="pt-1">{action}</div>}
    </GlassPanel>
  );
}

export function LoadingState({ label = 'Loading CareerVision workspace...' }) {
  return (
    <div className="flex flex-col items-center justify-center gap-3 py-10">
      <div className="h-7 w-7 rounded-full border-2 border-[var(--cv-soft)] border-t-[#6344F5] animate-spin" />
      <p className="text-xs font-medium text-[var(--cv-muted)]">{label}</p>
    </div>
  );
}
