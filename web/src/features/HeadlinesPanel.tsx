import { RefreshCw } from 'lucide-react'
import { useState } from 'react'
import { api } from '../api/client'
import { ErrorState, Loading } from '../components/ErrorState'
import { NewsList } from '../components/NewsList'
import { Panel, buttonClass } from '../components/Panel'
import { useApi } from '../hooks/useApi'

/** Latest headlines for one symbol, or for the whole watchlist and holdings. */
export function HeadlinesPanel({
  symbol,
  className = '',
  limit = 25,
}: {
  symbol?: string | null
  className?: string
  limit?: number
}) {
  const [refreshes, setRefreshes] = useState(0)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<Error | null>(null)
  const news = useApi(() => api.news(symbol ?? undefined, limit), [symbol, limit, refreshes])

  async function refresh() {
    setBusy(true)
    setError(null)
    try {
      await api.refreshNews()
      setRefreshes((n) => n + 1)
    } catch (err) {
      setError(err instanceof Error ? err : new Error('Something went wrong'))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Panel
      className={className}
      title={symbol ? `${symbol} · News` : 'Headlines'}
      action={
        <button
          type="button"
          onClick={() => void refresh()}
          disabled={busy}
          aria-label="Refresh headlines"
          title="Fetch the latest headlines from Alpaca"
          className={`${buttonClass} inline-grid h-6 w-6 place-items-center px-0`}
        >
          <RefreshCw
            size={12}
            strokeWidth={1.75}
            className={busy ? 'animate-spin' : ''}
            aria-hidden
          />
        </button>
      }
      flush
    >
      {error && (
        <div className="p-3">
          <ErrorState error={error} />
        </div>
      )}
      {news.error ? (
        <div className="p-3">
          <ErrorState error={news.error} onRetry={news.reload} />
        </div>
      ) : news.data ? (
        <div className="max-h-[420px] overflow-y-auto">
          <NewsList
            articles={news.data}
            empty="No headlines in the last few days. Use refresh to fetch them."
          />
        </div>
      ) : (
        <Loading />
      )}
      <p className="border-t border-line px-3 py-1.5 text-[11px] text-ink-muted">
        Benzinga via Alpaca. For reading only; strategies never trade on news.
      </p>
    </Panel>
  )
}
