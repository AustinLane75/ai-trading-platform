import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { tokens } from '../api/client'
import { mockApi, pair } from '../test/mockApi'
import { BacktestingPage } from './BacktestingPage'

const metrics = (r: number) => ({
  total_return: r,
  cagr: r / 2,
  max_drawdown: -0.12,
  volatility: 0.15,
  sharpe: 0.9,
  trades: 12,
  open_at_end: 0,
  win_rate: 0.58,
  avg_win: 900,
  avg_loss: -400,
  profit_factor: 1.7,
  avg_holding_days: 9,
  time_invested: 0.4,
})
const segment = (name: string, label: string) => ({
  name,
  label,
  start: '2020-01-02',
  end: '2026-11-30',
  strategy: metrics(0.31),
  benchmark: { ...metrics(0.85), trades: undefined },
  signals: 40,
  rejected: { 'Strategy position limit': 3 },
})
const run = {
  id: 'b1',
  name: 'Trend pullback',
  strategy_id: null,
  config: {},
  params: {
    start: '2020-01-01',
    end: '2026-11-30',
    initial_cash: 100000,
    slippage_bps: 5,
    commission_per_share: 0,
  },
  results: {
    segments: [
      segment('full', 'Whole period'),
      segment('train', 'Train'),
      segment('validation', 'Validation'),
      segment('test', 'Out-of-sample'),
    ],
    equity: [
      { date: '2020-01-02', strategy: 100000, benchmark: 100000 },
      { date: '2026-11-30', strategy: 131000, benchmark: 185000 },
    ],
    trades: [
      {
        symbol: 'AAPL',
        qty: 46,
        entry_date: '2026-11-02',
        entry_price: 216.7,
        exit_date: '2026-11-12',
        exit_price: 226.1,
        exit_reason: 'RSI 71.2 rose above 70',
        held_days: 8,
        pnl: 432.4,
        return_pct: 0.0434,
        open_at_end: false,
      },
    ],
    symbols: ['AAPL', 'SPY'],
    symbols_without_data: [],
    first_bar: '2016-01-04',
    last_bar: '2026-11-30',
    benchmark_symbol: 'SPY',
    notes: ['Survivorship bias: the test uses today’s watchlist.'],
  },
  created_at: '2026-12-02T03:00:00Z',
}

beforeEach(() => tokens.setPair(pair))
afterEach(() => {
  vi.unstubAllGlobals()
  tokens.clear()
})

describe('BacktestingPage', () => {
  it('runs a backtest and shows every period against SPY', async () => {
    const fetchMock = mockApi({
      'GET /strategies': [200, []],
      'GET /backtests': [200, []],
      'POST /backtests': [201, run],
    })
    render(
      <MemoryRouter>
        <BacktestingPage />
      </MemoryRouter>,
    )
    await userEvent.setup().click(await screen.findByRole('button', { name: 'Run backtest' }))
    expect(await screen.findByText('Out-of-sample')).toBeInTheDocument()
    const call = fetchMock.mock.calls.find(
      ([url, init]) => url === '/api/v1/backtests' && init?.method === 'POST',
    )
    const sent = JSON.parse(call?.[1]?.body as string)
    expect(sent).toMatchObject({ config: {}, slippage_bps: 5, initial_cash: 100000 })
    const periods = screen.getAllByRole('table')[0]
    expect(within(periods).getAllByText('+31.0%')).toHaveLength(4)
    expect(within(periods).getAllByText('+85.0%')).toHaveLength(4)
    expect(screen.getByText(/Strategy position limit \(3\)/)).toBeInTheDocument()
    expect(screen.getByText('RSI 71.2 rose above 70')).toBeInTheDocument()
  })

  it('shows why a run failed', async () => {
    mockApi({
      'GET /strategies': [200, []],
      'GET /backtests': [200, []],
      'POST /backtests': [422, { detail: 'No price history yet.' }],
    })
    render(
      <MemoryRouter>
        <BacktestingPage />
      </MemoryRouter>,
    )
    await userEvent.setup().click(await screen.findByRole('button', { name: 'Run backtest' }))
    expect(await screen.findByText('No price history yet.')).toBeInTheDocument()
  })
})
