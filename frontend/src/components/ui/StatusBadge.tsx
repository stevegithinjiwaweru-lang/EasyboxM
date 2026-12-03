export function StatusBadge({ status, label }: { status: string; label?: string }) {
  const tone = status === 'DELIVERED' || status === 'ACTIVE' || status === 'operational'
    ? 'bg-emerald-50 text-emerald-700 ring-emerald-200'
    : status === 'FAILED' || status === 'CANCELLED' || status === 'attention'
      ? 'bg-rose-50 text-rose-700 ring-rose-200'
      : status === 'PENDING' || status === 'PROCESSING' || status === 'READY_FOR_PICKUP'
        ? 'bg-amber-50 text-amber-800 ring-amber-200'
        : 'bg-slate-100 text-slate-700 ring-slate-200'
  return <span className={`inline-flex items-center rounded-full px-2.5 py-1 text-[10px] font-black uppercase tracking-wide ring-1 ring-inset ${tone}`}>{label ?? status.replaceAll('_', ' ')}</span>
}
