interface EmptyStateProps {
  icon?: string;
  title: string;
  message?: string;
  compact?: boolean;
}

export function EmptyState({ icon = '📭', title, message, compact = false }: EmptyStateProps) {
  return (
    <div
      className={`flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-600/70 text-center ${
        compact ? 'gap-1.5 px-3 py-5' : 'gap-2 px-4 py-8'
      }`}
    >
      <span className={compact ? 'text-2xl' : 'text-4xl'} aria-hidden="true">
        {icon}
      </span>
      <p className={`font-medium text-slate-300 ${compact ? 'text-sm' : 'text-base'}`}>{title}</p>
      {message && <p className="max-w-xs text-xs leading-relaxed text-slate-500">{message}</p>}
    </div>
  );
}
