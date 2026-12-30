import { GraduationCap, RefreshCw } from 'lucide-react'
import { useState } from 'react'
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api/client'
import type { CoachReview } from '../api/client'
import { ErrorState, Loading } from '../components/ErrorState'
import { Panel, buttonClass, primaryButtonClass } from '../components/Panel'
import { useApi } from '../hooks/useApi'
import { dateTime, plTone, signedMoney, signedPct, tradingDay } from '../lib/format'
import type { BacktestPreset } from './coach'

const headingClass = 'text-[11px] font-semibold uppercase tracking-[0.08em] text-ink-muted'
const show = (v: number | boolean | null) => (typeof v === 'boolean' ? (v ? 'on' : 'off') : `${v}`)

function Stat({
  label,
  value,
  tone = 'text-ink',
}: {
  label: string
  value: ReactNode
  tone?: string
}) {
  return (
    <div className="px-3 py-2">
      <dt className="text-[12px] text-ink-muted">{label}</dt>
      <dd className={`num text-[15px] ${tone}`}>{value}</dd>
    </div>
  )
}

function Stats({ stats: s }: { stats: CoachReview['stats'] }) {
  return (
    <dl className="grid grid-cols-2 border border-line sm:grid-cols-3 lg:grid-cols-6">
      <Stat
        label="Your account"
        value={signedPct(s.account_change)}
        tone={plTone(s.account_change)}
      />
      <Stat
        label="S&P 500 (SPY)"
        value={signedPct(s.benchmark_change)}
        tone={plTone(s.benchmark_change)}
      />
      <Stat label="Stocks bought" value={s.bought} />
      <Stat label="Trades finished" value={s.completed ? `${s.completed} (${s.winners} won)` : 0} />
      <Stat
        label="Gain/loss on those"
        value={s.completed ? signedMoney(s.realized_pl) : '—'}
        tone={s.completed ? plTone(s.realized_pl) : 'text-ink'}
      />
      <Stat label="Orders blocked" value={s.blocked} />
    </dl>
  )
}

function Suggestion({ s }: { s: CoachReview['suggestion'] }) {
  const change =
    s.kind === 'experiment' && `${s.setting_label}: ${show(s.current)} → ${show(s.proposed)}`
  const preset: BacktestPreset = s.config
    ? {
        config: s.config,
        name: `${s.strategy_name}: ${s.setting_label} ${show(s.proposed)}`.slice(0, 120),
      }
    : { strategyId: s.strategy_id ?? undefined }
  return (
    <section className="border-l-2 border-accent pl-3">
      <h3 className={headingClass}>One thing to try</h3>
      <p className="mt-1 font-medium text-ink">{s.title}</p>
      {change && (
        <p className="text-[12px] text-ink-muted">
          {s.strategy_name} · {change}
        </p>
      )}
      <p className="mt-1">{s.why}</p>
      {(s.kind === 'experiment' || s.kind === 'run_backtest') && (
        <Link
          to="/backtesting"
          state={preset}
          className={`${primaryButtonClass} mt-2 inline-flex items-center`}
        >
          Test it in Backtesting
        </Link>
      )}
      {s.kind === 'create_strategy' && (
        <Link
          to="/strategy-builder"
          className={`${primaryButtonClass} mt-2 inline-flex items-center`}
        >
          Open Strategy Builder
        </Link>
      )}
    </section>
  )
}

/** The weekly review: what happened, one lesson and one thing to test. Written every
 *  Sunday; the button spends one AI request to review the last seven days now. */
export function CoachPanel() {
  const latest = useApi(() => api.latestCoachReview())
  const [written, setWritten] = useState<CoachReview | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<Error | null>(null)
  const r = written ?? latest.data

  async function write() {
    setBusy(true)
    setError(null)
    try {
      setWritten(await api.writeCoachReview())
    } catch (err) {
      setError(err instanceof Error ? err : new Error('Something went wrong'))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Panel
      title={
        r
          ? `Weekly coach · ${tradingDay(r.period_start)} to ${tradingDay(r.period_end)}`
          : 'Weekly coach'
      }
      description="A look back at your week: what your strategies did, one lesson, and one idea to test."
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
          {busy ? 'Reviewing…' : 'Review last 7 days'}
        </button>
      }
    >
      {error && (
        <div className="mb-3">
          <ErrorState error={error} />
        </div>
      )}
      {latest.error && !r ? (
        <ErrorState error={latest.error} onRetry={latest.reload} />
      ) : !r && latest.loading ? (
        <Loading />
      ) : !r ? (
        <div className="flex items-start gap-2 py-4 text-ink-muted">
          <GraduationCap size={16} strokeWidth={1.5} className="mt-0.5 shrink-0" aria-hidden />
          <p>
            No review yet. Once you have a strategy, one is written every Sunday at 5 PM ET. Or
            review the last 7 days now.
          </p>
        </div>
      ) : (
        <div className="space-y-3 leading-relaxed">
          <p className="text-[15px] font-medium text-ink">{r.headline}</p>
          <Stats stats={r.stats} />
          <div className="grid gap-4 lg:grid-cols-3">
            <section>
              <h3 className={headingClass}>What happened</h3>
              <ul className="mt-1 list-disc space-y-0.5 pl-5">
                {r.recap.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            </section>
            <section>
              <h3 className={headingClass}>This week&rsquo;s lesson</h3>
              <p className="mt-1 font-medium text-ink">{r.lesson_title}</p>
              <p className="mt-1">{r.lesson}</p>
            </section>
            <Suggestion s={r.suggestion} />
          </div>
          <p className="text-[11px] text-ink-muted">
            Written by {r.model} at {dateTime(r.created_at)}. The coach only suggests: it never
            places trades or changes your strategies.
          </p>
        </div>
      )}
    </Panel>
  )
}
