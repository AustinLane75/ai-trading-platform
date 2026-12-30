import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { tokens } from '../api/client'
import { mockApi, pair } from '../test/mockApi'
import { SettingsPage } from './SettingsPage'
import { AuthProvider } from '../auth/AuthContext'
import { StrategiesPage } from './StrategiesPage'

const config = {
  template: 'trend_pullback',
  sma_fast: 50,
  sma_slow: 200,
  rsi_period: 14,
  rsi_entry_max: 40,
  require_macd_rising: true,
  min_down_days: 0,
  rsi_exit: 70,
  exit_below_sma_fast: false,
  exit_below_sma_slow: true,
  max_holding_days: 20,
  stop_atr_multiple: 2,
  risk_per_trade_pct: 1,
  max_positions: 5,
}
const strategy = {
  id: 's1',
  name: 'Pullback',
  status: 'draft',
  version: 1,
  config,
  created_at: '2026-12-01T00:00:00Z',
  updated_at: '2026-12-01T00:00:00Z',
}
const decision = {
  id: 'd1',
  strategy_id: 's1',
  strategy_name: 'Pullback',
  symbol: 'AAPL',
  action: 'buy',
  as_of: '2026-11-30',
  price: 216.1,
  reasons: ['RSI 33.3 is below 40 (a pullback)'],
  status: 'rejected',
  qty: 46,
  risk_reasons: ['Kill switch is on: new buys are blocked'],
  created_at: '2026-11-30T21:35:00Z',
  executed_at: null,
}
const risk = {
  max_position_pct: 10,
  max_exposure_pct: 100,
  max_daily_loss_pct: 3,
  max_open_positions: 10,
  trading_enabled: true,
}

const renderPage = (page: React.ReactNode) =>
  render(
    <MemoryRouter>
      <AuthProvider>{page}</AuthProvider>
    </MemoryRouter>,
  )

beforeEach(() => tokens.set(pair))
afterEach(() => {
  vi.unstubAllGlobals()
  tokens.clear()
})

describe('StrategiesPage', () => {
  it('shows rules, decisions with risk reasons, and activates a draft', async () => {
    const fetchMock = mockApi({
      'GET /strategies': [200, [strategy]],
      'GET /strategy-positions?strategy_id=s1': [200, []],
      'GET /decisions?strategy_id=s1': [200, [decision]],
      'POST /strategies/s1/activate': [200, { ...strategy, status: 'active' }],
    })
    renderPage(<StrategiesPage />)
    expect(await screen.findByLabelText('Buy when RSI is below')).toHaveValue(40)
    expect(await screen.findByText(/Risk engine: Kill switch is on/)).toHaveClass('text-loss')
    expect(screen.getByText('Nov 30, 2026')).toBeInTheDocument()

    await userEvent.setup().click(screen.getByRole('button', { name: 'Activate' }))
    expect(await screen.findByText(/is active/)).toBeInTheDocument()
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/v1/strategies/s1/activate',
      expect.objectContaining({ method: 'POST' }),
    )
  })

  it('blocks saving invalid rules', async () => {
    mockApi({
      'GET /strategies': [200, [strategy]],
      'GET /strategy-positions?strategy_id=s1': [200, []],
      'GET /decisions?strategy_id=s1': [200, []],
    })
    renderPage(<StrategiesPage />)
    const u = userEvent.setup()
    const fast = await screen.findByLabelText('Short-term average')
    await u.clear(fast)
    await u.type(fast, '200')
    expect(
      screen.getByText('Short-term average must be shorter than long-term average.'),
    ).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Save' })).toBeDisabled()
  })

  it('steps numbers with the side buttons and stops at the limits', async () => {
    mockApi({
      'GET /strategies': [200, [strategy]],
      'GET /strategy-positions?strategy_id=s1': [200, []],
      'GET /decisions?strategy_id=s1': [200, []],
    })
    renderPage(<StrategiesPage />)
    const u = userEvent.setup()
    const risk = await screen.findByLabelText('Risk per trade')
    await u.click(screen.getByRole('button', { name: 'Increase Risk per trade' }))
    expect(risk).toHaveValue(1.1)
    for (let i = 0; i < 15; i++) {
      await u.click(screen.getByRole('button', { name: 'Increase Risk per trade' }))
    }
    expect(risk).toHaveValue(2)
    expect(screen.getByRole('button', { name: 'Increase Risk per trade' })).toBeDisabled()
  })

  it('explains an empty list', async () => {
    mockApi({ 'GET /strategies': [200, []] })
    renderPage(<StrategiesPage />)
    expect(await screen.findByText(/never trades until you activate it/)).toBeInTheDocument()
  })
})

describe('SettingsPage', () => {
  it('needs a second click to stop trading', async () => {
    const fetchMock = mockApi({
      'GET /risk/settings': [200, risk],
      'POST /risk/kill-switch': [
        200,
        { trading_enabled: false, orders_cancelled: 0, positions_closed: 0 },
      ],
    })
    renderPage(<SettingsPage />)
    const u = userEvent.setup()
    await u.click(await screen.findByRole('button', { name: 'Stop all trading' }))
    expect(fetchMock).not.toHaveBeenCalledWith('/api/v1/risk/kill-switch', expect.anything())
    await u.click(screen.getByRole('button', { name: 'Confirm stop' }))
    expect(await screen.findByText(/Trading stopped\. 0 unfilled/)).toBeInTheDocument()
    const call = fetchMock.mock.calls.find(([url]) => url === '/api/v1/risk/kill-switch')
    expect(JSON.parse(call?.[1]?.body as string)).toEqual({
      engaged: true,
      close_positions: false,
    })
  })

  it('validates and saves limits', async () => {
    mockApi({
      'GET /risk/settings': [200, risk],
      'PUT /risk/settings': [200, { ...risk, max_position_pct: 5 }],
    })
    renderPage(<SettingsPage />)
    const u = userEvent.setup()
    const field = await screen.findByLabelText('Total invested')
    await u.clear(field)
    await u.type(field, '150')
    const panel = screen.getByText('Risk limits').closest('section') as HTMLElement
    expect(within(panel).getByText(/must be between 10 and 100/)).toBeInTheDocument()
    expect(within(panel).getByRole('button', { name: 'Save limits' })).toBeDisabled()
  })
})
