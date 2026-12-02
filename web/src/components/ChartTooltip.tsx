/** Shared tooltip box for Recharts, styled to match the app. */
export function ChartTooltip({
  title,
  rows,
}: {
  title: string
  rows: { label: string; value: string; color?: string }[]
}) {
  return (
    <div className="rounded-lg border border-line bg-panel-raised px-3 py-2 text-xs shadow-xl shadow-black/30">
      <p className="mb-1 text-ink-muted">{title}</p>
      {rows.map((row) => (
        <p key={row.label} className="flex items-center gap-2 tabular-nums text-ink">
          {row.color && (
            <span className="h-0.5 w-3 rounded" style={{ background: row.color }} aria-hidden />
          )}
          <span className="text-ink-muted">{row.label}</span>
          <span className="ml-auto pl-4 font-medium">{row.value}</span>
        </p>
      ))}
    </div>
  )
}
