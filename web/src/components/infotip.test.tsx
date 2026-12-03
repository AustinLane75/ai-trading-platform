import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { GLOSSARY } from '../lib/glossary'
import { Term } from './InfoTip'
import { Table } from './Table'

describe('InfoTip', () => {
  it('explains a term on hover, focus or tap, and hides on Escape', async () => {
    const u = userEvent.setup()
    render(<Term k="rsi">RSI</Term>)
    const button = screen.getByRole('button', { name: 'About RSI' })
    expect(screen.queryByRole('tooltip')).not.toBeInTheDocument()

    await u.hover(button)
    expect(screen.getByRole('tooltip')).toHaveTextContent(GLOSSARY.rsi)
    expect(button).toHaveAccessibleDescription(GLOSSARY.rsi)
    await u.unhover(button)
    expect(screen.queryByRole('tooltip')).not.toBeInTheDocument()

    await u.click(button) // a tap on a phone
    expect(screen.getByRole('tooltip')).toBeInTheDocument()
    await u.keyboard('{Escape}')
    expect(screen.queryByRole('tooltip')).not.toBeInTheDocument()
  })

  it('adds explanations to table headers', async () => {
    render(
      <Table
        columns={[{ header: 'Sharpe', info: 'sharpe', cell: (r: { v: number }) => r.v }]}
        rows={[{ v: 1 }]}
        rowKey={(r) => String(r.v)}
        empty=""
      />,
    )
    await userEvent.setup().hover(screen.getByRole('button', { name: 'About Sharpe' }))
    expect(screen.getByRole('tooltip')).toHaveTextContent(/bumpy/)
  })
})

describe('GLOSSARY', () => {
  it('keeps every explanation short enough to read in a tooltip', () => {
    for (const text of Object.values(GLOSSARY)) expect(text.length).toBeLessThan(320)
  })
})
