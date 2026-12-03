import { ApiError } from '../api/client'
import { buttonClass } from './Panel'

/** Explains a failed load. Missing Alpaca keys get setup steps instead of an error. */
export function ErrorState({ error, onRetry }: { error: Error; onRetry?: () => void }) {
  if (error instanceof ApiError && error.code === 'broker_not_configured') {
    return (
      <div className="border border-line border-l-2 border-l-paper bg-panel p-3">
        <p className="font-medium text-ink">Connect your Alpaca paper account</p>
        <ol className="mt-2 list-decimal space-y-0.5 pl-5 text-ink-muted">
          <li>Sign in at alpaca.markets and open the Paper Trading dashboard.</li>
          <li>Generate an API key and secret.</li>
          <li>
            Add them to <code className="num text-ink">.env</code> as{' '}
            <code className="num text-ink">ALPACA_API_KEY</code> and{' '}
            <code className="num text-ink">ALPACA_SECRET_KEY</code>, then run{' '}
            <code className="num text-ink">make up</code>.
          </li>
        </ol>
      </div>
    )
  }
  if (error instanceof ApiError && error.code === 'ai_not_configured') {
    return (
      <div className="border border-line border-l-2 border-l-paper bg-panel p-3">
        <p className="font-medium text-ink">Connect OpenAI to use AI features</p>
        <ol className="mt-2 list-decimal space-y-0.5 pl-5 text-ink-muted">
          <li>At platform.openai.com, add prepaid credit and set a monthly spend limit.</li>
          <li>Create an API key.</li>
          <li>
            Add it to <code className="num text-ink">.env</code> as{' '}
            <code className="num text-ink">OPENAI_API_KEY</code>, then run{' '}
            <code className="num text-ink">make up</code>.
          </li>
        </ol>
      </div>
    )
  }
  return (
    <div
      role="alert"
      className="flex items-center justify-between gap-4 border border-line border-l-2 border-l-loss bg-panel px-3 py-2"
    >
      <span className="text-ink">{error.message}</span>
      {onRetry && (
        <button type="button" onClick={onRetry} className={buttonClass}>
          Retry
        </button>
      )}
    </div>
  )
}

export function Loading({ label = 'Loading…' }: { label?: string }) {
  return <p className="px-3 py-6 text-center text-ink-muted">{label}</p>
}
