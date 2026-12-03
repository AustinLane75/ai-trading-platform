import { Plus, RefreshCw, X } from 'lucide-react'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { api } from '../api/client'
import type { SymbolSummary } from '../api/client'
import { ErrorState, Loading } from '../components/ErrorState'
import { HeadlinesPanel } from '../features/HeadlinesPanel'
import { PageHeader, Panel, buttonClass, inputClass, primaryButtonClass } from '../components/Panel'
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
    { header: 'Symbol', cell: (s) => <span className="font-semibold">{s.symbol}</span> },
    { header: 'Price', info: 'price', cell: (s) => money(s.last_close), align: 'right' },
    {
      header: 'Change',
      info: 'changePct',
      cell: (s) => <span className={plTone(s.change_pct)}>{signedPct(s.change_pct)}</span>,
      align: 'right',
    },
    {
      header: 'RSI',
      info: 'rsi',
      cell: (s) => <span className={rsiTone(s.rsi_14)}>{num(s.rsi_14, 1)}</span>,
      align: 'right',
    },
    { header: '50-day avg', info: 'sma50', cell: (s) => money(s.sma_50), align: 'right' },
    { header: '200-day avg', info: 'sma200', cell: (s) => money(s.sma_200), align: 'right' },
    {
      header: 'Trend',
      info: 'trend',
      cell: (s) =>
        s.above_sma_200 == null ? (
          <span className="text-ink-muted">—</span>
        ) : s.above_sma_200 ? (
          <span className="text-gain">Uptrend</span>
        ) : (
          <span className="text-loss">Downtrend</span>
        ),
    },
    {
      header: 'Momentum',
      info: 'macd',
      cell: (s) =>
        s.macd_hist == null ? (
          '—'
        ) : (
          <span className={plTone(s.macd_hist)}>
            {s.macd_hist > 0 ? 'Strengthening' : 'Weakening'}
          </span>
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
          title={`Remove ${s.symbol}`}
          className="inline-grid h-5 w-5 place-items-center text-ink-muted hover:text-loss"
        >
          <X size={13} strokeWidth={1.75} aria-hidden />
        </button>
      ),
      align: 'right',
    },
  ]

  const error = watchlists.error ?? summary.error
  const nothingCached =
    summary.data && summary.data.length > 0 && summary.data.every((s) => !s.as_of)

  return (
    <div className="mx-auto max-w-[1400px] space-y-3">
      <PageHeader
        title="Market Scanner"
        subtitle="Your watchlist with simple daily signals. Active strategies only trade symbols listed here."
        action={
          <div className="flex items-center gap-2">
            <form onSubmit={add} className="flex items-center gap-1">
              <input
                aria-label="Add symbol"
                placeholder="Symbol"
                value={newSymbol}
                onChange={(e) => setNewSymbol(e.target.value)}
                className={`${inputClass} w-24 uppercase placeholder:normal-case`}
              />
              <button
                type="submit"
                disabled={busy}
                className={`${buttonClass} inline-flex items-center gap-1`}
              >
                <Plus size={13} strokeWidth={1.75} aria-hidden />
                Add
              </button>
            </form>
            <button
              type="button"
              onClick={() => void sync()}
              disabled={busy}
              className={`${primaryButtonClass} inline-flex items-center gap-1.5`}
            >
              <RefreshCw
                size={13}
                strokeWidth={1.75}
                className={busy ? 'animate-spin' : ''}
                aria-hidden
              />
              {busy ? 'Syncing…' : 'Sync prices'}
            </button>
          </div>
        }
      />
      {message && (
        <p role="status" className={message.tone === 'ok' ? 'text-ink-muted' : 'text-loss'}>
          {message.text}
        </p>
      )}
      {error ? (
        <ErrorState error={error} onRetry={summary.reload} />
      ) : (
        <div className="grid grid-cols-1 gap-3 xl:grid-cols-5">
          <Panel
            className="xl:col-span-3"
            title={`${watchlist?.name ?? 'Watchlist'}${summary.data ? ` (${summary.data.length})` : ''}`}
            flush
          >
            {nothingCached && (
              <p className="border-b border-line px-3 py-2 text-paper">
                No prices downloaded yet. Click “Sync prices”.
              </p>
            )}
            {summary.data ? (
              <Table
                columns={columns}
                rows={summary.data}
                rowKey={(s) => s.symbol}
                selectedKey={symbol}
                empty="Your watchlist is empty. Add a symbol above."
                onRowClick={(s) => setSelected(s.symbol)}
              />
            ) : (
              <Loading />
            )}
          </Panel>
          <div className="space-y-3 xl:col-span-2">
            <Panel title={symbol ? `${symbol} · Daily` : 'Chart'}>
              {!symbol ? (
                <p className="py-16 text-center text-ink-muted">Sync prices, then pick a symbol.</p>
              ) : bars.error ? (
                <ErrorState error={bars.error} />
              ) : bars.data && bars.data.length ? (
                <PriceChart bars={bars.data} />
              ) : (
                <Loading />
              )}
            </Panel>
            {symbol && <HeadlinesPanel symbol={symbol} limit={15} />}
          </div>
        </div>
      )}
    </div>
  )
}
