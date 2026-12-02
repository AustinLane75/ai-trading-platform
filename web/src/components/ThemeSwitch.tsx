import { Monitor, Moon, Sun } from 'lucide-react'
import { useState } from 'react'
import { getThemePreference, setThemePreference } from '../lib/theme'
import type { ThemePreference } from '../lib/theme'

const OPTIONS: { value: ThemePreference; label: string; Icon: typeof Sun }[] = [
  { value: 'system', label: 'Match system', Icon: Monitor },
  { value: 'light', label: 'Light', Icon: Sun },
  { value: 'dark', label: 'Dark', Icon: Moon },
]

/** Three-way theme control: follow the computer's setting, or force light or dark. */
export function ThemeSwitch() {
  const [preference, setPreference] = useState<ThemePreference>(getThemePreference)
  return (
    <div role="group" aria-label="Theme" className="inline-flex border border-line-strong">
      {OPTIONS.map(({ value, label, Icon }, i) => (
        <button
          key={value}
          type="button"
          title={label}
          aria-label={label}
          aria-pressed={preference === value}
          onClick={() => {
            setThemePreference(value)
            setPreference(value)
          }}
          className={`grid h-6 w-7 place-items-center ${i > 0 ? 'border-l border-line-strong' : ''} ${
            preference === value ? 'bg-panel text-ink' : 'text-ink-muted hover:text-ink'
          }`}
        >
          <Icon size={13} strokeWidth={1.75} aria-hidden />
        </button>
      ))}
    </div>
  )
}
