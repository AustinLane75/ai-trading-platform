/** Number formatting shared by every page, so money always looks the same. */

const usd = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' })
const usdCompact = new Intl.NumberFormat('en-US', {
  style: 'currency',
  currency: 'USD',
  notation: 'compact',
  maximumFractionDigits: 1,
})

export const money = (value: number | null | undefined) => (value == null ? '—' : usd.format(value))

export const moneyCompact = (value: number) => usdCompact.format(value)

/** +$1,234.56 / −$12.00 */
export const signedMoney = (value: number | null | undefined) =>
  value == null ? '—' : `${value >= 0 ? '+' : '−'}${usd.format(Math.abs(value))}`

/** 0.0123 → +1.23% */
export const signedPct = (ratio: number | null | undefined, digits = 2) =>
  ratio == null ? '—' : `${ratio >= 0 ? '+' : '−'}${Math.abs(ratio * 100).toFixed(digits)}%`

export const num = (value: number | null | undefined, digits = 2) =>
  value == null ? '—' : value.toLocaleString('en-US', { maximumFractionDigits: digits })

export const plTone = (value: number | null | undefined) =>
  value == null || value === 0 ? 'text-ink' : value > 0 ? 'text-gain' : 'text-loss'

export const dateTime = (iso: string | null) =>
  iso
    ? new Date(iso).toLocaleString('en-US', {
        month: 'short',
        day: 'numeric',
        hour: 'numeric',
        minute: '2-digit',
      })
    : '—'

export const shortDate = (iso: string) =>
  new Date(iso).toLocaleDateString('en-US', { month: 'short', day: 'numeric' })

/** Market times are shown in New York time, the exchange's own clock. */
export const marketTime = (iso: string, withDay = false) =>
  `${new Date(iso).toLocaleString('en-US', {
    timeZone: 'America/New_York',
    ...(withDay ? { weekday: 'short' } : {}),
    hour: 'numeric',
    minute: '2-digit',
  })} ET`

/** A calendar date with no time ("2026-11-30"), shown as-is in every timezone. */
export const tradingDay = (day: string | null) =>
  day
    ? new Date(`${day}T12:00:00Z`).toLocaleDateString('en-US', {
        timeZone: 'UTC',
        month: 'short',
        day: 'numeric',
        year: 'numeric',
      })
    : '—'
