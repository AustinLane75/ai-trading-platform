import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { tokens } from '../api/client'
import { BacktestingPage } from '../routes/BacktestingPage'
import { mockApi, pair } from '../test/mockApi'
import { CoachPanel } from './CoachPanel'

const config = { template: 'trend_pullback', rsi_entry_max: 35 }
const review = {
  period_start: '2026-12-21',
  period_end: '2026-12-27',
  headline: 'A quiet week with one winning trade.',
  stats: {
    account_change: 0.012,
    benchmark_change: null,
    bought: 1,
    completed: 2,
    winners: 1,
    realized_pl: -50,
    blocked: 0,
  },
  recap: ['Dip buyer sold AAPL.'],
  lesson_title: 'Two trades prove little',
  lesson: 'It takes many trades to tell skill from luck.',
  suggestion: {
    kind: 'experiment',
    title: 'Test waiting for deeper dips',
    why: 'It shows whether pickier buys win more often.',
    strategy_id: 's1',
    strategy_name: 'Dip buyer',
    setting: 'rsi_entry_max',
    setting_label: 'Buy when RSI is below',
    current: 40,
    proposed: 35,
    config,
  },
  model: 'gpt-6.2-sol',
  created_at: '2026-12-27T22:05:00Z',
}
const strategy = { id: 's1', name: 'Dip buyer', status: 'active', version: 1, config: {} }

const show = () =>
  render(
    <MemoryRouter>
      <Routes>
        <Route path="/" element={<CoachPanel />} />
        <Route path="/backtesting" element={<BacktestingPage />} />
      </Routes>
    </MemoryRouter>,
  )

beforeEach(() => tokens.setPair(pair))
afterEach(() => {
  vi.unstubAllGlobals()
  tokens.clear()
})

describe('CoachPanel', () => {
  it('writes a review on demand', async () => {
    mockApi({ 'GET /ai/coach/latest': [200, null], 'POST /ai/coach': [200, review] })
    show()
    expect(await screen.findByText(/No review yet/)).toBeInTheDocument()
    await userEvent.setup().click(screen.getByRole('button', { name: 'Review last 7 days' }))
    expect(await screen.findByText(review.headline)).toBeInTheDocument()
    expect(screen.getByText('+1.20%')).toHaveClass('text-gain')
    expect(screen.getByText('2 (1 won)')).toBeInTheDocument()
    expect(screen.getByText('−$50.00')).toHaveClass('text-loss')
    expect(screen.getByText(/never places trades or changes/)).toBeInTheDocument()
  })

  it('opens the suggested rules in Backtesting without touching the strategy', async () => {
    const fetchMock = mockApi({
      'GET /ai/coach/latest': [200, review],
      'GET /strategies': [200, [strategy]],
      'GET /backtests': [200, []],
      'POST /backtests': [422, { detail: 'No price history yet.' }],
    })
    show()
    const user = userEvent.setup()
    await user.click(await screen.findByRole('link', { name: 'Test it in Backtesting' }))
    expect(screen.getByLabelText('Strategy')).toHaveDisplayValue(
      'Dip buyer: Buy when RSI is below 35',
    )
    await user.click(screen.getByRole('button', { name: 'Run backtest' }))
    await screen.findByText('No price history yet.')
    const post = fetchMock.mock.calls.find(([, init]) => init?.method === 'POST')!
    const body = JSON.parse(post[1]!.body as string)
    expect(body.config).toEqual(config)
    expect(body.strategy_id).toBeUndefined()
    const writes = fetchMock.mock.calls.filter(([, init]) => (init?.method ?? 'GET') !== 'GET')
    expect(writes).toHaveLength(1)
  })

  it('preselects a strategy that still needs its first backtest', async () => {
    const suggestion = { ...review.suggestion, kind: 'run_backtest', config: null }
    mockApi({
      'GET /ai/coach/latest': [200, { ...review, suggestion }],
      'GET /strategies': [200, [strategy]],
      'GET /backtests': [200, []],
    })
    show()
    await userEvent.setup().click(await screen.findByRole('link', { name: /Test it/ }))
    await screen.findByRole('option', { name: 'Dip buyer (v1)' })
    expect(screen.getByLabelText('Strategy')).toHaveValue('s1')
  })
})
