/** A small row of toggle buttons, e.g. chart periods. */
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
    <div
      role="group"
      aria-label={label}
      className="inline-flex rounded-md border border-line p-0.5"
    >
      {options.map((option) => (
        <button
          key={option}
          type="button"
          aria-pressed={option === value}
          onClick={() => onChange(option)}
          className={`rounded px-2.5 py-1 text-xs transition-colors ${
            option === value ? 'bg-panel-raised text-ink' : 'text-ink-muted hover:text-ink'
          }`}
        >
          {option}
        </button>
      ))}
    </div>
  )
}
