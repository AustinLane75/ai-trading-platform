import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { tokens } from '../api/client'
import { mockApi, pair } from '../test/mockApi'
import { DashboardPage } from './DashboardPage'
import { ScannerPage } from './ScannerPage'

const account = {
  environment: 'paper',
  status: 'ACTIVE',
  currency: 'USD',
  equity: 101250,
  last_equity: 100750,
  cash: 91000,
  buying_power: 182000,
  long_market_value: 10250,
  day_pl: 500,
  day_pl_pct: 0.00496,
  trading_blocked: false,
  account_blocked: false,
}
const history = {
  period: '1M',
  timeframe: '1D',
  base_value: 100000,
  points: [
    { timestamp: '2026-11-27T05:00:00Z', equity: 100000, profit_loss: 0, profit_loss_pct: 0 },
    {
      timestamp: '2026-11-28T05:00:00Z',
      equity: 101250,
      profit_loss: 1250,
      profit_loss_pct: 0.0125,
    },
  ],
}
const position = {
  symbol: 'SPY',
  side: 'long',
  qty: 15,
  avg_entry_price: 650,
  current_price: 683.33,
  market_value: 10250,
  cost_basis: 9750,
  unrealized_pl: 450,
  unrealized_pl_pct: 0.0513,
  unrealized_intraday_pl: 120,
  change_today_pct: 0.01,
}
const clock = {
  timestamp: '2026-12-01T21:00:00Z',
  is_open: false,
  next_open: '2026-12-02T14:30:00Z',
  next_close: '2026-12-02T21:00:00Z',
}

function renderPage(page: React.ReactNode) {
  return render(<MemoryRouter>{page}</MemoryRouter>)
}

beforeEach(() => tokens.setPair(pair))
afterEach(() => {
  vi.unstubAllGlobals()
  tokens.clear()
})

describe('DashboardPage', () => {
  it('shows equity, daily and overall P&L and positions', async () => {
    mockApi({
      'GET /account': [200, account],
      'GET /portfolio/equity-history?period=1M': [200, history],
      'GET /portfolio/equity-history?period=1A': [200, history],
      'GET /portfolio/positions': [200, [position]],
      'GET /orders?status=all&limit=5': [200, []],
      'GET /market/clock': [200, clock],
    })
    renderPage(<DashboardPage />)
    expect(await screen.findByText('$101,250.00')).toBeInTheDocument()
    expect(screen.getByText('+$500.00')).toBeInTheDocument()
    expect(await screen.findByText('+$1,250.00')).toBeInTheDocument()
    expect(await screen.findByText('SPY')).toBeInTheDocument()
    expect(screen.getByText('No orders yet.')).toBeInTheDocument()
    expect(await screen.findByText(/Market closed/)).toBeInTheDocument()
  })

  it('explains how to connect Alpaca when keys are missing', async () => {
    mockApi({ 'GET /account': [503, { detail: 'not connected', code: 'broker_not_configured' }] })
    renderPage(<DashboardPage />)
    expect(await screen.findByText('Connect your Alpaca paper account')).toBeInTheDocument()
  })
})

describe('ScannerPage', () => {
  const summary = [
    {
      symbol: 'SPY',
      as_of: '2026-11-28T05:00:00Z',
      last_close: 683.33,
      change_pct: 0.01,
      sma_50: 670,
      sma_200: 640,
      rsi_14: 72.4,
      macd_hist: 0.5,
      atr_14: 6.1,
      above_sma_200: true,
    },
    {
      symbol: 'XLE',
      as_of: '2026-11-28T05:00:00Z',
      last_close: 88.1,
      change_pct: -0.02,
      sma_50: 90,
      sma_200: 92,
      rsi_14: 28.0,
      macd_hist: -0.2,
      atr_14: 1.4,
      above_sma_200: false,
    },
  ]

  it('lists watchlist symbols with indicators and syncs on demand', async () => {
    const fetchMock = mockApi({
      'GET /watchlists': [200, [{ id: 'w1', name: 'Core universe', symbols: ['SPY', 'XLE'] }]],
      'GET /market/watchlist-summary': [200, summary],
      'GET /market/bars/SPY?limit=250': [200, []],
      'POST /market/sync': [200, { symbols: 2, bars_written: 1000, missing: [] }],
    })
    renderPage(<ScannerPage />)
    const table = await screen.findByRole('table')
    expect(within(table).getByText('▲ Above 200-day')).toBeInTheDocument()
    expect(within(table).getByText('▼ Below 200-day')).toBeInTheDocument()
    expect(within(table).getByText('72.4')).toHaveClass('text-loss')

    await userEvent.setup().click(screen.getByRole('button', { name: 'Sync prices' }))
    expect(await screen.findByText(/Downloaded 1,000 daily bars for 2 symbols/)).toBeInTheDocument()
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/v1/market/sync',
      expect.objectContaining({ method: 'POST' }),
    )
  })

  it('shows the API reason when a symbol cannot be added', async () => {
    mockApi({
      'GET /watchlists': [200, [{ id: 'w1', name: 'Core universe', symbols: [] }]],
      'GET /market/watchlist-summary': [200, []],
      'POST /watchlists/w1/symbols': [
        422,
        { detail: 'NOPE is not a tradable US stock or ETF on Alpaca' },
      ],
    })
    renderPage(<ScannerPage />)
    const u = userEvent.setup()
    await u.type(await screen.findByLabelText('Add symbol'), 'nope')
    await u.click(screen.getByRole('button', { name: 'Add' }))
    expect(await screen.findByText(/not a tradable US stock/)).toBeInTheDocument()
  })
})
