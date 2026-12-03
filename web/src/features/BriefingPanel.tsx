import { FileText, RefreshCw } from 'lucide-react'
import { useState } from 'react'
import { api } from '../api/client'
import type { Briefing } from '../api/client'
import { ErrorState, Loading } from '../components/ErrorState'
import { Panel, buttonClass, linkClass } from '../components/Panel'
import { useApi } from '../hooks/useApi'
import { dateTime, tradingDay } from '../lib/format'

function Section({ title, items }: { title: string; items: string[] }) {
  if (!items.length) return null
  return (
    <div>
      <h3 className="text-[11px] font-semibold uppercase tracking-[0.08em] text-ink-muted">
        {title}
      </h3>
      <ul className="mt-1 list-disc space-y-0.5 pl-5">
        {items.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
    </div>
  )
}

/** The AI's end-of-day summary. Written automatically after the close on weekdays;
 *  "Write now" spends one AI request and replaces today's. */
export function BriefingPanel({ className = '' }: { className?: string }) {
  const latest = useApi(() => api.latestBriefing())
  const [written, setWritten] = useState<Briefing | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<Error | null>(null)
  const b = written ?? latest.data

  async function write() {
    setBusy(true)
    setError(null)
    try {
      setWritten(await api.writeBriefing())
    } catch (err) {
      setError(err instanceof Error ? err : new Error('Something went wrong'))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Panel
      className={className}
      title={b ? `Daily briefing · ${tradingDay(b.day)}` : 'Daily briefing'}
      action={
        <button
          type="button"
          onClick={() => void write()}
          disabled={busy}
          className={`${buttonClass} inline-flex h-6 items-center gap-1.5 px-2 text-[12px]`}
          title="Uses one AI request"
        >
          <RefreshCw
            size={12}
            strokeWidth={1.75}
            className={busy ? 'animate-spin' : ''}
            aria-hidden
          />
          {busy ? 'Writing…' : b ? 'Rewrite' : 'Write now'}
        </button>
      }
    >
      {error && (
        <div className="mb-3">
          <ErrorState error={error} />
        </div>
      )}
      {latest.error ? (
        <ErrorState error={latest.error} onRetry={latest.reload} />
      ) : !b && latest.loading ? (
        <Loading />
      ) : !b ? (
        <div className="flex items-start gap-2 py-4 text-ink-muted">
          <FileText size={16} strokeWidth={1.5} className="mt-0.5 shrink-0" aria-hidden />
          <p>
            No briefing yet. One is written at 4:30 PM ET each weekday, after the close. Or write
            one now.
          </p>
        </div>
      ) : (
        <div className="space-y-3 leading-relaxed">
          <p className="text-[15px] font-medium text-ink">{b.headline}</p>
          <div className="grid gap-3 md:grid-cols-2">
            <Section title="Account" items={b.account} />
            <Section title="Strategy activity" items={b.activity} />
          </div>
          {b.news.length > 0 && (
            <div>
              <h3 className="text-[11px] font-semibold uppercase tracking-[0.08em] text-ink-muted">
                In the news
              </h3>
              <dl className="mt-1 divide-y divide-line border-y border-line">
                {b.news.map((n) => (
                  <div key={n.symbol} className="grid grid-cols-[4.5rem_1fr] gap-3 py-1.5">
                    <dt className="font-semibold">{n.symbol}</dt>
                    <dd>
                      {n.note}{' '}
                      <span className="text-[12px]">
                        {n.articles.map((a, i) => (
                          <a
                            key={a.id}
                            href={a.url}
                            target="_blank"
                            rel="noopener noreferrer"
                            title={a.headline}
                            className={`${linkClass} ml-1`}
                          >
                            [{i + 1}]
                          </a>
                        ))}
                      </span>
                    </dd>
                  </div>
                ))}
              </dl>
            </div>
          )}
          <p className="text-[11px] text-ink-muted">
            Written by {b.model} at {dateTime(b.created_at)} from your account, decisions and
            headlines. Not advice; news never drives the strategies.
          </p>
        </div>
      )}
    </Panel>
  )
}
