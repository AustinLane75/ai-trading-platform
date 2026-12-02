import { useState } from 'react'
import type { FormEvent } from 'react'
import { api } from '../api/client'
import type { SymbolSummary } from '../api/client'
import { ErrorState, Loading } from '../components/ErrorState'
import { PageHeader, Panel } from '../components/Panel'
import { PriceChart } from '../components/PriceChart'
import { Table } from '../components/Table'
import type { Column } from '../components/Table'
import { useApi } from '../hooks/useApi'
import { money, num, plTone, signedPct } from '../lib/format'

function rsiTone(value: number | null) {
  if (value == null) return 'text-ink-muted'
  if (value >= 70) return 'text-loss'
  if (value <= 30) return 'text-gain'
  return 'text-ink'
}

export function ScannerPage() {
  const watchlists = useApi(() => api.watchlists())
  const summary = useApi(() => api.watchlistSummary())
  const [selected, setSelected] = useState<string | null>(null)
  const [newSymbol, setNewSymbol] = useState('')
  const [message, setMessage] = useState<{ tone: 'ok' | 'error'; text: string } | null>(null)
  const [busy, setBusy] = useState(false)
  const [refreshes, setRefreshes] = useState(0)
  const watchlist = watchlists.data?.[0]
  const symbol = selected ?? summary.data?.find((s) => s.as_of)?.symbol ?? null
  const bars = useApi(() => (symbol ? api.bars(symbol) : Promise.resolve([])), [symbol, refreshes])

  async function run(action: () => Promise<string>) {
    setBusy(true)
    setMessage(null)
    try {
      setMessage({ tone: 'ok', text: await action() })
      watchlists.reload()
      summary.reload()
      setRefreshes((n) => n + 1)
    } catch (err) {
      setMessage({
        tone: 'error',
        text: err instanceof Error ? err.message : 'Something went wrong',
      })
    } finally {
      setBusy(false)
    }
  }

  const sync = () =>
    run(async () => {
      const result = await api.syncBars()
      const missing = result.missing.length ? ` No data for ${result.missing.join(', ')}.` : ''
      return `Downloaded ${result.bars_written.toLocaleString()} daily bars for ${result.symbols} symbols.${missing}`
    })

  const add = (event: FormEvent) => {
    event.preventDefault()
    if (!watchlist || !newSymbol.trim()) return
    const value = newSymbol.trim().toUpperCase()
    void run(async () => {
      await api.addSymbol(watchlist.id, value)
      setNewSymbol('')
      return `Added ${value}. Sync to download its prices.`
    })
  }

  const remove = (value: string) =>
    watchlist &&
    run(async () => {
      await api.removeSymbol(watchlist.id, value)
      if (selected === value) setSelected(null)
      return `Removed ${value}.`
    })

  const columns: Column<SymbolSummary>[] = [
    {
      header: 'Symbol',
      cell: (s) => (
        <span className={`font-medium ${s.symbol === symbol ? 'text-accent' : ''}`}>
          {s.symbol}
        </span>
      ),
    },
    { header: 'Last close', cell: (s) => money(s.last_close), align: 'right' },
    {
      header: 'Change',
      cell: (s) => <span className={plTone(s.change_pct)}>{signedPct(s.change_pct)}</span>,
      align: 'right',
    },
    {
      header: 'RSI 14',
      cell: (s) => <span className={rsiTone(s.rsi_14)}>{num(s.rsi_14, 1)}</span>,
      align: 'right',
    },
    {
      header: 'Trend',
      cell: (s) =>
        s.above_sma_200 == null ? (
          <span className="text-ink-muted">—</span>
        ) : s.above_sma_200 ? (
          <span className="text-gain">▲ Above 200-day</span>
        ) : (
          <span className="text-loss">▼ Below 200-day</span>
        ),
    },
    {
      header: 'MACD',
      cell: (s) =>
        s.macd_hist == null ? (
          '—'
        ) : (
          <span className={plTone(s.macd_hist)}>{s.macd_hist > 0 ? 'Bullish' : 'Bearish'}</span>
        ),
    },
    {
      header: '',
      cell: (s) => (
        <button
          type="button"
          aria-label={`Remove ${s.symbol}`}
          onClick={(e) => {
            e.stopPropagation()
            void remove(s.symbol)
          }}
          className="text-ink-muted hover:text-loss"
        >
          ✕
        </button>
      ),
      align: 'right',
    },
  ]

  const error = watchlists.error ?? summary.error
  const nothingCached =
    summary.data && summary.data.length > 0 && summary.data.every((s) => !s.as_of)

  return (
    <div className="mx-auto max-w-6xl">
      <PageHeader
        title="Market Scanner"
        subtitle="Your watchlist with daily indicators. Strategy signals arrive in Phase 3."
        action={
          <div className="flex items-center gap-2">
            <form onSubmit={add} className="flex items-center gap-2">
              <input
                aria-label="Add symbol"
                placeholder="Add symbol"
                value={newSymbol}
                onChange={(e) => setNewSymbol(e.target.value)}
                className="w-28 rounded-md border border-line bg-surface px-2.5 py-1.5 text-sm uppercase outline-none placeholder:normal-case focus:border-accent"
              />
              <button
                type="submit"
                disabled={busy}
                className="rounded-md border border-line px-3 py-1.5 text-sm text-ink-muted hover:text-ink disabled:opacity-60"
              >
                Add
              </button>
            </form>
            <button
              type="button"
              onClick={() => void sync()}
              disabled={busy}
              className="rounded-md bg-accent px-3 py-1.5 text-sm font-medium text-white hover:bg-accent/90 disabled:opacity-60"
            >
              {busy ? 'Working…' : 'Sync prices'}
            </button>
          </div>
        }
      />
      {message && (
        <p
          role="status"
          className={`mb-4 text-sm ${message.tone === 'ok' ? 'text-ink-muted' : 'text-loss'}`}
        >
          {message.text}
        </p>
      )}
      {error ? (
        <ErrorState error={error} onRetry={summary.reload} />
      ) : (
        <div className="grid grid-cols-1 gap-4 xl:grid-cols-5">
          <Panel className="xl:col-span-3" title={watchlist?.name ?? 'Watchlist'}>
            {nothingCached && (
              <p className="mb-3 text-sm text-paper">
                No prices downloaded yet. Click “Sync prices”.
              </p>
            )}
            {summary.data ? (
              <Table
                columns={columns}
                rows={summary.data}
                rowKey={(s) => s.symbol}
                empty="Your watchlist is empty. Add a symbol above."
                onRowClick={(s) => setSelected(s.symbol)}
              />
            ) : (
              <Loading />
            )}
          </Panel>
          <Panel className="xl:col-span-2" title={symbol ? `${symbol} · daily` : 'Chart'}>
            {!symbol ? (
              <p className="py-16 text-center text-sm text-ink-muted">
                Sync prices, then pick a symbol.
              </p>
            ) : bars.error ? (
              <ErrorState error={bars.error} />
            ) : bars.data && bars.data.length ? (
              <PriceChart bars={bars.data} />
            ) : (
              <Loading />
            )}
          </Panel>
        </div>
      )}
    </div>
  )
}
