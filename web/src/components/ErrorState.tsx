import { ApiError } from '../api/client'

/** Explains a failed load. Missing Alpaca keys get setup steps instead of an error. */
export function ErrorState({ error, onRetry }: { error: Error; onRetry?: () => void }) {
  if (error instanceof ApiError && error.code === 'broker_not_configured') {
    return (
      <div className="rounded-xl border border-paper/30 bg-paper/5 p-5 text-sm">
        <p className="font-medium text-paper">Connect your Alpaca paper account</p>
        <ol className="mt-3 list-decimal space-y-1 pl-5 text-ink-muted">
          <li>Sign in at alpaca.markets and open the Paper Trading dashboard.</li>
          <li>Generate an API key and secret.</li>
          <li>
            Add them to <code className="text-ink">.env</code> as{' '}
            <code className="text-ink">ALPACA_API_KEY</code> and{' '}
            <code className="text-ink">ALPACA_SECRET_KEY</code>, then run{' '}
            <code className="text-ink">make up</code>.
          </li>
        </ol>
      </div>
    )
  }
  return (
    <div
      role="alert"
      className="flex items-center justify-between gap-4 rounded-xl border border-loss/30 bg-loss/5 p-4 text-sm"
    >
      <span className="text-ink">{error.message}</span>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="rounded-md border border-line px-3 py-1 text-ink-muted hover:text-ink"
        >
          Retry
        </button>
      )}
    </div>
  )
}

export function Loading({ label = 'Loading…' }: { label?: string }) {
  return <p className="py-8 text-center text-sm text-ink-muted">{label}</p>
}
