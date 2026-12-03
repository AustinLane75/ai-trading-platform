import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { tokens } from '../api/client'
import { mockApi, pair } from '../test/mockApi'
import { StrategiesPage } from './StrategiesPage'
import { StrategyBuilderPage } from './StrategyBuilderPage'

const config = {
  template: 'trend_pullback',
  sma_fast: 50,
  sma_slow: 200,
  rsi_period: 14,
  rsi_entry_max: 35,
  require_macd_rising: true,
  min_down_days: 0,
  rsi_exit: 70,
  exit_below_sma_fast: false,
  exit_below_sma_slow: true,
  max_holding_days: 10,
  stop_atr_multiple: 2,
  risk_per_trade_pct: 0.5,
  max_positions: 5,
}
const draft = {
  name: 'Careful tech dips',
  summary: 'Buys short pullbacks in uptrends and exits within two weeks.',
  reasoning: ['Ten-day holding period matches "within two weeks".'],
  unsupported: ['Short selling'],
  config,
  model: 'gpt-6.2-sol',
}
const status = { configured: true, model: 'gpt-6.2-sol', used_today: 3, daily_limit: 50 }
const render_ = (page: React.ReactNode) => render(<MemoryRouter>{page}</MemoryRouter>)

beforeEach(() => tokens.setPair(pair))
afterEach(() => {
  vi.unstubAllGlobals()
  tokens.clear()
})

describe('StrategyBuilderPage', () => {
  it('drafts settings, highlights changes, and saves only on request', async () => {
    const fetchMock = mockApi({
      'GET /ai/status': [200, status],
      'POST /ai/strategy-draft': [200, draft],
      'POST /strategies': [
        201,
        { id: 's1', name: draft.name, status: 'draft', version: 1, config },
      ],
    })
    render_(<StrategyBuilderPage />)
    const u = userEvent.setup()
    expect(await screen.findByText(/AI requests today/)).toHaveTextContent('3 of 50')
    await u.type(screen.getByLabelText('Strategy description'), 'Careful dip buying, short holds')
    await u.click(screen.getByRole('button', { name: 'Draft strategy' }))
    expect(await screen.findByText(draft.summary)).toBeInTheDocument()
    expect(screen.getByText('Short selling')).toBeInTheDocument()
    expect(screen.getByText('(default 20)')).toBeInTheDocument()
    expect(fetchMock).not.toHaveBeenCalledWith('/api/v1/strategies', expect.anything())

    await u.click(screen.getByRole('button', { name: 'Save as draft strategy' }))
    expect(await screen.findByText(/Saved “Careful tech dips” as a draft/)).toBeInTheDocument()
    const call = fetchMock.mock.calls.find(([url]) => url === '/api/v1/strategies')
    expect(JSON.parse(call?.[1]?.body as string)).toMatchObject({ source: 'ai', config })
  })

  it('explains how to connect OpenAI when no key is set', async () => {
    mockApi({ 'GET /ai/status': [200, { ...status, configured: false }] })
    render_(<StrategyBuilderPage />)
    expect(await screen.findByText('Connect OpenAI to use AI features')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Draft strategy' })).toBeDisabled()
  })
})

describe('Decision log explanations', () => {
  it('shows the AI explanation under the log', async () => {
    mockApi({
      'GET /strategies': [
        200,
        [
          {
            id: 's1',
            name: 'Pullback',
            status: 'active',
            version: 1,
            config,
            created_at: '2026-12-01T00:00:00Z',
            updated_at: '2026-12-01T00:00:00Z',
          },
        ],
      ],
      'GET /strategy-positions?strategy_id=s1': [200, []],
      'GET /decisions?strategy_id=s1': [
        200,
        [
          {
            id: 'd1',
            strategy_id: 's1',
            strategy_name: 'Pullback',
            symbol: 'NVDA',
            action: 'buy',
            as_of: '2026-11-26',
            price: 171.32,
            reasons: ['RSI 37.8 is below 40 (a pullback)'],
            status: 'rejected',
            qty: 58,
            risk_reasons: ['Daily loss 3.12% reached the 3% limit'],
            created_at: '2026-11-26T21:35:00Z',
            executed_at: null,
          },
        ],
      ],
      'POST /ai/explain/decisions/d1': [
        200,
        {
          summary: 'The account was already down 3% today, so new buys were paused.',
          points: ['This limit stops one bad day from getting worse.'],
          model: 'gpt-6.2-sol',
        },
      ],
    })
    render_(<StrategiesPage />)
    await userEvent.setup().click(await screen.findByRole('button', { name: 'Explain' }))
    expect(await screen.findByText(/already down 3% today/)).toBeInTheDocument()
    expect(screen.getByText('This limit stops one bad day from getting worse.')).toBeInTheDocument()
  })
})
