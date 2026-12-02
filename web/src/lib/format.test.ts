import { describe, expect, it } from 'vitest'
import { money, plTone, signedMoney, signedPct } from './format'

describe('format', () => {
  it('formats money and signs', () => {
    expect(money(1234.5)).toBe('$1,234.50')
    expect(money(null)).toBe('—')
    expect(signedMoney(500)).toBe('+$500.00')
    expect(signedMoney(-12)).toBe('−$12.00')
    expect(signedPct(0.0123)).toBe('+1.23%')
    expect(signedPct(-0.5, 1)).toBe('−50.0%')
  })

  it('colors gains and losses', () => {
    expect(plTone(1)).toBe('text-gain')
    expect(plTone(-1)).toBe('text-loss')
    expect(plTone(0)).toBe('text-ink')
  })
})
