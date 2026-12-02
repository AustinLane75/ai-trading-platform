/** A row of joined toggle buttons, e.g. chart periods. */
export function Segmented<T extends string>({
  options,
  value,
  onChange,
  label,
}: {
  options: readonly T[]
  value: T
  onChange: (value: T) => void
  label: string
}) {
  return (
    <div role="group" aria-label={label} className="inline-flex border border-line-strong">
      {options.map((option, i) => (
        <button
          key={option}
          type="button"
          aria-pressed={option === value}
          onClick={() => onChange(option)}
          className={`h-6 px-2 text-[11px] font-medium uppercase ${i > 0 ? 'border-l border-line-strong' : ''} ${
            option === value ? 'bg-ink text-surface' : 'text-ink-muted hover:text-ink'
          }`}
        >
          {option}
        </button>
      ))}
    </div>
  )
}
