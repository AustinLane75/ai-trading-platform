export function StatCard({
  label,
  value,
  detail,
  tone = 'text-ink',
}: {
  label: string
  value: string
  detail?: string
  tone?: string
}) {
  return (
    <div className="rounded-xl border border-line bg-panel px-5 py-4">
      <p className="text-xs font-medium uppercase tracking-wider text-ink-muted">{label}</p>
      <p className={`mt-2 text-2xl font-semibold tabular-nums tracking-tight ${tone}`}>{value}</p>
      {detail && <p className="mt-1 text-xs tabular-nums text-ink-muted">{detail}</p>}
    </div>
  )
}
