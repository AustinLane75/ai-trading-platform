import { render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { ReportCard, Scorecard } from '../api/client'
import { tokens } from '../api/client'
import { mockApi, pair } from '../test/mockApi'
import { ReportCardView } from './ReportCardPanel'
import { TrackRecord } from './TrackRecord'

const card: ReportCard = {
  grade: 'B',
  score: 82,
  summary: 'Solid, with a weak spot or two worth understanding.',
  checks: [
    {
      key: 'benchmark',
      label: 'Beat buying and holding SPY',
      mark: 'pass',
      points: 25,
      max_points: 25,
      detail: '+80.0% vs SPY +50.0%',
    },
    {
      key: 'out_of_sample',
      label: 'Held up on data it never saw',
      mark: 'partial',
      points: 12,
      max_points: 30,
      detail: 'Out-of-sample +2.0%, but well below earlier years',
    },
    {
      key: 'sample',
      label: 'Enough trades to trust',
      mark: 'fail',
      points: 0,
      max_points: 15,
      detail: '4 completed trades (30+ is best)',
    },
  ],
}

const scorecard: Scorecard = {
  strategy_id: 's1',
  strategy_name: 'Core pullback',
  strategy_status: 'active',
  report_card: card,
  health: {
    status: 'off_track',
    headline: 'Off track: results are well below what the backtest says is normal.',
    checks: [{ label: 'Average trade', live: '-2.50%', expected: '+1.13%', status: 'off' }],
    live_trades: 6,
    running_since: '2026-10-01',
    baseline_id: 'b1',
    baseline_name: 'Core pullback',
    baseline_same_rules: true,
  },
  readiness: {
    done: 1,
    total: 4,
    items: [
      { label: 'Backtest grade C or better', done: true, detail: 'Grade B' },
      { label: '20 completed paper trades', done: false, detail: '6 so far' },
    ],
  },
}

beforeEach(() => tokens.setPair(pair))
afterEach(() => {
  vi.unstubAllGlobals()
  tokens.clear()
})

describe('ReportCardView', () => {
  it('shows the grade and each check with its result', () => {
    render(<ReportCardView card={card} />)
    expect(screen.getByRole('img', { name: 'Grade B' })).toHaveTextContent('B')
    expect(screen.getByText('Score 82 of 100')).toBeInTheDocument()
    expect(screen.getByLabelText('Partly')).toBeInTheDocument()
    expect(screen.getByLabelText('Failed')).toBeInTheDocument()
    expect(screen.getByText('12/30')).toBeInTheDocument()
  })
})

describe('TrackRecord', () => {
  it('shows grade, health against the backtest, and an optional readiness guide', async () => {
    mockApi({ 'GET /scorecards/s1': [200, scorecard] })
    render(
      <MemoryRouter>
        <TrackRecord strategyId="s1" version={1} />
      </MemoryRouter>,
    )
    expect(await screen.findByText('Off track.')).toHaveClass('text-loss')
    expect(
      screen.getByText(/Paper trading since Oct 1, 2026 · 6 completed trades/),
    ).toBeInTheDocument()
    const row = screen.getByText('Average trade').closest('tr') as HTMLElement
    expect(within(row).getByText('-2.50%')).toHaveClass('text-loss')
    expect(screen.getByText(/Ready for real money\? · 1 of 4/)).toBeInTheDocument()
    expect(screen.getByText(/not a requirement/)).toBeInTheDocument()
  })
})
