import { Play, Trash2 } from 'lucide-react'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { useLocation } from 'react-router-dom'
import { api } from '../api/client'
import type { Backtest, BacktestSegment, BacktestSummary, BacktestTrade } from '../api/client'
import { BacktestChart } from '../components/BacktestChart'
import { ErrorState, Loading } from '../components/ErrorState'
import { GradeBadge } from '../components/GradeBadge'
import { Term } from '../components/InfoTip'
import { NumberInput } from '../components/NumberInput'
import { PageHeader, Panel, inputClass, primaryButtonClass } from '../components/Panel'
import { Table } from '../components/Table'
import type { Column } from '../components/Table'
import type { BacktestPreset } from '../features/coach'
import { ReportCardPanel } from '../features/ReportCardPanel'
import { useApi } from '../hooks/useApi'
import { money, num, plTone, signedMoney, signedPct, tradingDay } from '../lib/format'

const DEFAULT_RULES = 'default'
const PRESET = 'preset'
const isoDay = (d: Date) => d.toISOString().slice(0, 10)
const yesterday = () => isoDay(new Date(Date.now() - 86_400_000))
const pct = (ratio: number | null | undefined) =>
  ratio == null ? '—' : `${(ratio * 100).toFixed(1)}%`

export function BacktestingPage() {
  const strategies = useApi(() => api.strategies())
  const runs = useApi(() => api.backtests())
  // The weekly coach links here with something to test already filled in.
  const preset = useLocation().state as BacktestPreset | null
  const [strategyId, setStrategyId] = useState(
    preset?.config ? PRESET : (preset?.strategyId ?? DEFAULT_RULES),
  )
  const [start, setStart] = useState('2020-01-01')
  const [end, setEnd] = useState(yesterday)
  const [cash, setCash] = useState(100_000)
  const [slippage, setSlippage] = useState(5)
  const [commission, setCommission] = useState(0)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [result, setResult] = useState<Backtest | null>(null)

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const run = await api.runBacktest({
        ...(strategyId === DEFAULT_RULES
          ? { config: {} }
          : strategyId === PRESET
            ? { config: preset?.config, name: preset?.name }
            : { strategy_id: strategyId }),
        start,
        end,
        initial_cash: cash,
        slippage_bps: slippage,
        commission_per_share: commission,
      })
      setResult(run)
      runs.reload()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Something went wrong')
    } finally {
      setBusy(false)
    }
  }

  const open = async (id: string) => {
    setError(null)
    try {
      setResult(await api.backtest(id))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Something went wrong')
    }
  }

  const remove = async (id: string) => {
    await api.deleteBacktest(id)
    if (result?.id === id) setResult(null)
    runs.reload()
  }

  const runColumns: Column<BacktestSummary>[] = [
    {
      header: 'Grade',
      cell: (r) => (r.grade ? <GradeBadge grade={r.grade} size="sm" /> : '—'),
    },
    { header: 'Strategy', cell: (r) => <span className="font-semibold">{r.name}</span> },
    { header: 'Period', cell: (r) => `${r.start.slice(0, 4)}–${r.end.slice(0, 4)}` },
    {
      header: 'Return',
      cell: (r) => <span className={plTone(r.total_return)}>{signedPct(r.total_return, 1)}</span>,
      align: 'right',
    },
    {
      header: 'SPY',
      cell: (r) => (
        <span className={plTone(r.benchmark_return)}>{signedPct(r.benchmark_return, 1)}</span>
      ),
      align: 'right',
    },
    {
      header: '',
      cell: (r) => (
        <button
          type="button"
          aria-label={`Delete backtest ${r.name}`}
          title="Delete"
          onClick={(e) => {
            e.stopPropagation()
            void remove(r.id)
          }}
          className="inline-grid h-5 w-5 place-items-center text-ink-muted hover:text-loss"
        >
          <Trash2 size={13} strokeWidth={1.75} aria-hidden />
        </button>
      ),
      align: 'right',
    },
  ]

  return (
    <div className="mx-auto max-w-[1400px] space-y-3">
      <PageHeader
        title="Backtesting"
        subtitle="See how a strategy would have done on past prices, with the same rules, costs and limits as live."
      />
      <div className="grid grid-cols-1 gap-3 xl:grid-cols-5">
        <Panel
          className="xl:col-span-3"
          title="New backtest"
          description="Pick a strategy and a date range. Results are compared with simply buying and holding SPY."
        >
          <form onSubmit={submit} className="grid grid-cols-1 gap-x-6 gap-y-2 md:grid-cols-2">
            <label className="flex items-center justify-between gap-2">
              <span>Strategy</span>
              <select
                aria-label="Strategy"
                value={strategyId}
                onChange={(e) => setStrategyId(e.target.value)}
                className={`${inputClass} w-56`}
              >
                {preset?.config && <option value={PRESET}>{preset.name}</option>}
                <option value={DEFAULT_RULES}>Trend pullback (default rules)</option>
                {strategies.data?.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name} (v{s.version})
                  </option>
                ))}
              </select>
            </label>
            <label className="flex items-center justify-between gap-2">
              <span>Starting cash</span>
              <span className="flex items-center gap-1">
                <NumberInput
                  label="Starting cash"
                  min={1000}
                  max={10_000_000}
                  step={1000}
                  value={cash}
                  onChange={setCash}
                  width="w-24"
                />
                <span className="w-16 text-[11px] text-ink-muted">USD</span>
              </span>
            </label>
            <label className="flex items-center justify-between gap-2">
              <span>From</span>
              <input
                type="date"
                aria-label="From"
                min="2016-01-01"
                value={start}
                onChange={(e) => setStart(e.target.value)}
                className={`${inputClass} num w-56`}
              />
            </label>
            <div className="flex items-center justify-between gap-2">
              <Term k="slippage">Slippage</Term>
              <span className="flex items-center gap-1">
                <NumberInput
                  label="Slippage"
                  min={0}
                  max={100}
                  step={1}
                  value={slippage}
                  onChange={setSlippage}
                  width="w-24"
                />
                <span className="w-16 text-[11px] text-ink-muted">bps / trade</span>
              </span>
            </div>
            <label className="flex items-center justify-between gap-2">
              <span>To</span>
              <input
                type="date"
                aria-label="To"
                max={yesterday()}
                value={end}
                onChange={(e) => setEnd(e.target.value)}
                className={`${inputClass} num w-56`}
              />
            </label>
            <div className="flex items-center justify-between gap-2">
              <Term k="commission">Commission</Term>
              <span className="flex items-center gap-1">
                <NumberInput
                  label="Commission"
                  min={0}
                  max={0.05}
                  step={0.005}
                  value={commission}
                  onChange={setCommission}
                  width="w-24"
                />
                <span className="w-16 text-[11px] text-ink-muted">$ / share</span>
              </span>
            </div>
            <div className="flex items-center gap-3 md:col-span-2">
              <button
                type="submit"
                disabled={busy}
                className={`${primaryButtonClass} inline-flex items-center gap-1`}
              >
                <Play size={13} strokeWidth={1.75} aria-hidden />
                {busy ? 'Running…' : 'Run backtest'}
              </button>
              <span className="text-ink-muted">
                {busy
                  ? 'The first run downloads older prices from Alpaca, which can take a minute.'
                  : 'Uses your watchlist symbols and your risk limits from Settings.'}
              </span>
            </div>
            {strategyId === PRESET && (
              <p className="text-ink-muted md:col-span-2">
                The coach&rsquo;s test: <span className="text-ink">{preset?.name}</span>. Run it,
                then compare its grade with your strategy&rsquo;s own backtest over the same dates.
                Your strategy keeps its current rules.
              </p>
            )}
            {error && <p className="text-loss md:col-span-2">{error}</p>}
          </form>
        </Panel>
        <Panel className="xl:col-span-2" title="Past runs" flush>
          {runs.error ? (
            <ErrorState error={runs.error} onRetry={runs.reload} />
          ) : runs.data ? (
            <Table
              columns={runColumns}
              rows={runs.data}
              rowKey={(r) => r.id}
              selectedKey={result?.id ?? null}
              onRowClick={(r) => void open(r.id)}
              empty="No backtests yet."
            />
          ) : (
            <Loading />
          )}
        </Panel>
      </div>
      {result && <Results backtest={result} />}
    </div>
  )
}

function Results({ backtest }: { backtest: Backtest }) {
  const { results, params } = backtest
  const full = results.segments[0]
  const rejected = Object.entries(full.rejected).sort((a, b) => b[1] - a[1])
  return (
    <>
      <Panel
        title={`${backtest.name} · ${tradingDay(full.start)} to ${tradingDay(full.end)}`}
        flush
      >
        <Table
          columns={segmentColumns(results.benchmark_symbol)}
          rows={results.segments}
          rowKey={(s) => s.name}
          empty=""
        />
        <p className="border-t border-line px-3 py-2 text-ink-muted">
          Train, validation and out-of-sample are back-to-back slices (60/20/20) that each start
          with {money(params.initial_cash)}. Rules that only look good in the first slice are
          probably fit to that period. Slippage {params.slippage_bps} bps per fill, commission{' '}
          {money(params.commission_per_share)} per share.
        </p>
      </Panel>
      <div className="grid grid-cols-1 gap-3 xl:grid-cols-3">
        <Panel className="xl:col-span-2" title="Account value">
          <BacktestChart backtest={backtest} />
        </Panel>
        {backtest.report_card && <ReportCardPanel card={backtest.report_card} />}
      </div>
      <div className="grid grid-cols-1 gap-3">
        <Panel title="How to read this">
          <ul className="list-disc space-y-1 pl-4 text-ink-muted">
            {results.notes.map((note) => (
              <li key={note}>{note}</li>
            ))}
            <li>
              {full.signals} buy signals over the whole period.
              {rejected.length > 0 &&
                ` Risk engine blocked: ${rejected.map(([k, v]) => `${k} (${v})`).join(', ')}.`}
            </li>
            {results.symbols_without_data.length > 0 && (
              <li>No price history for {results.symbols_without_data.join(', ')}.</li>
            )}
          </ul>
        </Panel>
      </div>
      <Panel title={`Trades (${results.trades.length})`} flush>
        <div className="max-h-[420px] overflow-y-auto">
          <Table
            columns={tradeColumns}
            rows={[...results.trades].reverse()}
            rowKey={(t) => `${t.symbol}-${t.entry_date}`}
            empty="The rules never bought anything in this period."
          />
        </div>
      </Panel>
    </>
  )
}

function segmentColumns(benchmark: string): Column<BacktestSegment>[] {
  const tone = (s: BacktestSegment) =>
    s.strategy.total_return != null &&
    s.benchmark.total_return != null &&
    s.strategy.total_return >= s.benchmark.total_return
      ? 'text-gain'
      : 'text-ink'
  return [
    {
      header: 'Period',
      info: 'splits',
      cell: (s) => <span className={s.name === 'full' ? 'font-semibold' : ''}>{s.label}</span>,
    },
    { header: 'Dates', cell: (s) => `${tradingDay(s.start)} – ${tradingDay(s.end)}` },
    {
      header: 'Return',
      info: 'totalReturn',
      cell: (s) => (
        <span className={plTone(s.strategy.total_return)}>
          {signedPct(s.strategy.total_return, 1)}
        </span>
      ),
      align: 'right',
    },
    {
      header: benchmark,
      info: 'benchmark',
      cell: (s) => (
        <span className={plTone(s.benchmark.total_return)}>
          {signedPct(s.benchmark.total_return, 1)}
        </span>
      ),
      align: 'right',
    },
    {
      header: 'Per year',
      info: 'cagr',
      cell: (s) => <span className={tone(s)}>{signedPct(s.strategy.cagr, 1)}</span>,
      align: 'right',
    },
    {
      header: 'Worst drop',
      info: 'drawdown',
      cell: (s) => pct(s.strategy.max_drawdown),
      align: 'right',
    },
    {
      header: `${benchmark} worst drop`,
      cell: (s) => pct(s.benchmark.max_drawdown),
      align: 'right',
    },
    { header: 'Sharpe', info: 'sharpe', cell: (s) => num(s.strategy.sharpe, 2), align: 'right' },
    { header: 'Trades', cell: (s) => num(s.strategy.trades, 0), align: 'right' },
    { header: 'Win rate', info: 'winRate', cell: (s) => pct(s.strategy.win_rate), align: 'right' },
    {
      header: 'Profit factor',
      info: 'profitFactor',
      cell: (s) => num(s.strategy.profit_factor, 2),
      align: 'right',
    },
    {
      header: 'Time invested',
      info: 'timeInvested',
      cell: (s) => pct(s.strategy.time_invested),
      align: 'right',
    },
  ]
}

const tradeColumns: Column<BacktestTrade>[] = [
  { header: 'Symbol', cell: (t) => <span className="font-semibold">{t.symbol}</span> },
  { header: 'Bought', cell: (t) => tradingDay(t.entry_date) },
  { header: 'Sold', cell: (t) => (t.open_at_end ? 'Still open' : tradingDay(t.exit_date)) },
  { header: 'Shares', cell: (t) => num(t.qty, 0), align: 'right' },
  { header: 'Bought at', cell: (t) => money(t.entry_price), align: 'right' },
  { header: 'Sold at', cell: (t) => money(t.exit_price), align: 'right' },
  { header: 'Days held', cell: (t) => num(t.held_days, 0), align: 'right' },
  {
    header: 'Gain/loss',
    cell: (t) => <span className={plTone(t.pnl)}>{signedMoney(t.pnl)}</span>,
    align: 'right',
  },
  {
    header: 'Return',
    cell: (t) => <span className={plTone(t.return_pct)}>{signedPct(t.return_pct, 1)}</span>,
    align: 'right',
  },
  { header: 'Why it sold', cell: (t) => <span className="text-ink-muted">{t.exit_reason}</span> },
]
