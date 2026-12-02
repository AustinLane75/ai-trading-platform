/** Shared tooltip box for Recharts. */
export function ChartTooltip({
  title,
  rows,
}: {
  title: string
  rows: { label: string; value: string; color?: string }[]
}) {
  return (
    <div className="border border-line-strong bg-panel px-2.5 py-1.5 text-[12px]">
      <p className="mb-0.5 text-ink-muted">{title}</p>
      {rows.map((row) => (
        <p key={row.label} className="flex items-center gap-2 text-ink">
          {row.color && (
            <span className="h-0.5 w-3" style={{ background: row.color }} aria-hidden />
          )}
          <span className="text-ink-muted">{row.label}</span>
          <span className="num ml-auto pl-4">{row.value}</span>
        </p>
      ))}
    </div>
  )
}
