import { ChevronDown, ChevronUp } from 'lucide-react'

/** A number field with a small up/down stepper attached to its right edge,
 *  so the arrows never cover the value. */
export function NumberInput({
  id,
  label,
  value,
  min,
  max,
  step,
  onChange,
  disabled = false,
  width = 'w-14',
}: {
  id?: string
  label: string
  value: number
  min: number
  max: number
  step: number
  onChange: (value: number) => void
  disabled?: boolean
  width?: string
}) {
  const decimals = (String(step).split('.')[1] ?? '').length
  const nudge = (direction: 1 | -1) => {
    const base = Number.isFinite(value) ? value : min
    const next = Math.min(max, Math.max(min, base + direction * step))
    onChange(Number(next.toFixed(decimals)))
  }
  const stepClass =
    'grid h-1/2 w-4 place-items-center text-ink-muted hover:bg-panel hover:text-ink disabled:opacity-40'

  return (
    <span className="inline-flex h-6 items-stretch border border-line-strong bg-panel focus-within:border-accent">
      <input
        id={id}
        type="number"
        aria-label={label}
        min={min}
        max={max}
        step={step}
        value={Number.isFinite(value) ? value : ''}
        disabled={disabled}
        onChange={(e) => onChange(e.target.valueAsNumber)}
        className={`num ${width} bg-transparent px-1.5 text-right text-ink outline-none`}
      />
      <span className="flex flex-col border-l border-line-strong bg-panel-2">
        <button
          type="button"
          tabIndex={-1}
          aria-label={`Increase ${label}`}
          disabled={disabled || value >= max}
          onClick={() => nudge(1)}
          className={`${stepClass} border-b border-line`}
        >
          <ChevronUp size={10} strokeWidth={2} aria-hidden />
        </button>
        <button
          type="button"
          tabIndex={-1}
          aria-label={`Decrease ${label}`}
          disabled={disabled || value <= min}
          onClick={() => nudge(-1)}
          className={stepClass}
        >
          <ChevronDown size={10} strokeWidth={2} aria-hidden />
        </button>
      </span>
    </span>
  )
}
