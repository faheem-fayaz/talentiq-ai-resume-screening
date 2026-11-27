/* Small shared UI components: states, score rings, badges, dialogs */

export function Spinner({ className = "h-5 w-5" }) {
  return (
    <svg className={`animate-spin text-indigo-500 ${className}`} viewBox="0 0 24 24" fill="none">
      <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
      <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v4a4 4 0 00-4 4H4z" />
    </svg>
  );
}

export function Loading({ label = "Loading…" }) {
  return (
    <div className="flex items-center justify-center gap-3 py-16 text-slate-500">
      <Spinner /> <span className="text-sm">{label}</span>
    </div>
  );
}

export function ErrorState({ message, onRetry }) {
  return (
    <div className="flex flex-col items-center gap-3 py-16">
      <div className="text-red-500 text-4xl">⚠</div>
      <p className="text-sm text-slate-600 max-w-md text-center">{message}</p>
      {onRetry && (
        <button className="btn-secondary" onClick={onRetry}>Try again</button>
      )}
    </div>
  );
}

export function EmptyState({ icon = "📭", title, hint, action }) {
  return (
    <div className="flex flex-col items-center gap-2 py-16 text-center">
      <div className="text-4xl">{icon}</div>
      <h3 className="text-base font-semibold text-slate-700">{title}</h3>
      {hint && <p className="text-sm text-slate-500 max-w-sm">{hint}</p>}
      {action && <div className="mt-2">{action}</div>}
    </div>
  );
}

export function ScoreBadge({ score }) {
  if (score == null) return <span className="badge-gray">Not screened</span>;
  const color = score >= 70 ? "badge-green" : score >= 50 ? "badge-amber" : "badge-red";
  return <span className={color}>{Math.round(score)}/100</span>;
}

export function StatusBadge({ status }) {
  const map = {
    new: ["badge-gray", "New"],
    screened: ["badge-blue", "Screened"],
    shortlisted: ["badge-green", "Shortlisted"],
    rejected: ["badge-red", "Rejected"],
    open: ["badge-green", "Open"],
    closed: ["badge-gray", "Closed"],
    pending: ["badge-amber", "Pending"],
    reviewed: ["badge-blue", "Reviewed"],
    dismissed: ["badge-gray", "Dismissed"],
  };
  const [cls, label] = map[status] || ["badge-gray", status];
  return <span className={cls}>{label}</span>;
}

export function ScoreRing({ value, size = 72 }) {
  const v = Math.max(0, Math.min(100, value ?? 0));
  const stroke = v >= 70 ? "#059669" : v >= 50 ? "#d97706" : "#dc2626";
  const r = (size - 10) / 2;
  const c = 2 * Math.PI * r;
  return (
    <svg width={size} height={size} className="shrink-0">
      <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="#e2e8f0" strokeWidth="6" />
      <circle
        cx={size / 2} cy={size / 2} r={r} fill="none" stroke={stroke} strokeWidth="6"
        strokeLinecap="round" strokeDasharray={c} strokeDashoffset={c * (1 - v / 100)}
        transform={`rotate(-90 ${size / 2} ${size / 2})`}
      />
      <text x="50%" y="50%" textAnchor="middle" dy="4" fontSize={size / 4} fontWeight="700" fill="#1e293b">
        {Math.round(v)}
      </text>
    </svg>
  );
}

/* ---- Toasts moved to toast.jsx (fast-refresh friendly) ---- */

/* ---- Confirmation dialog ---- */
export function ConfirmDialog({ open, title, message, confirmLabel = "Delete", danger = true, onConfirm, onCancel }) {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-[90] flex items-center justify-center bg-slate-900/50 p-4">
      <div className="card w-full max-w-md p-6">
        <h3 className="text-lg font-semibold text-slate-800">{title}</h3>
        <p className="mt-2 text-sm text-slate-600">{message}</p>
        <div className="mt-5 flex justify-end gap-2">
          <button className="btn-secondary" onClick={onCancel}>Cancel</button>
          <button className={danger ? "btn-danger" : "btn-primary"} onClick={onConfirm}>
            {confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}
