import { CheckCircle2, Circle } from 'lucide-react'
import { Link } from 'react-router-dom'
import { api } from '../api/client'
import type { Scorecard } from '../api/client'
import { ErrorState, Loading } from '../components/ErrorState'
import { GradeBadge } from '../components/GradeBadge'
import { Panel, linkClass } from '../components/Panel'
import { useApi } from '../hooks/useApi'
import { tradingDay } from '../lib/format'
import { HEALTH } from './health'

const CHECK_TONE = { ok: 'text-gain', watch: 'text-paper', off: 'text-loss' } as const

function Grade({ card }: { card: Scorecard }) {
  const rc = card.report_card
  return (
    <section>
      <h3 className="text-[11px] font-semibold uppercase tracking-[0.08em] text-ink-muted">
        Report card
      </h3>
      {rc ? (
        <div className="mt-2 flex items-center gap-3">
          <GradeBadge grade={rc.grade} size="lg" />
          <div>
            <p className="text-ink">{rc.summary}</p>
            <p className="text-[12px] text-ink-muted">
              From the backtest “{card.health.baseline_name}”
              {card.health.baseline_same_rules ? '' : ' (older rules)'}
            </p>
          </div>
        </div>
      ) : (
        <p className="mt-2 text-ink-muted">
          No grade yet.{' '}
          <Link to="/backtesting" className={linkClass}>
            Backtest this strategy
          </Link>{' '}
          to get one.
        </p>
      )}
    </section>
  )
}

function Health({ card }: { card: Scorecard }) {
  const h = card.health
  const s = HEALTH[h.status]
  return (
    <section>
      <h3 className="text-[11px] font-semibold uppercase tracking-[0.08em] text-ink-muted">
        Is it still working?
      </h3>
      <p className="mt-2">
        <span className={`font-semibold ${s.tone}`}>{s.word}.</span>{' '}
        <span className="text-ink">{h.headline.replace(/^[^:]+: /, '')}</span>
      </p>
      {h.running_since && (
        <p className="text-[12px] text-ink-muted">
          Paper trading since {tradingDay(h.running_since)} · {h.live_trades} completed trades
        </p>
      )}
      {h.checks.length > 0 && (
        <table className="mt-2 w-full border-y border-line text-[12px]">
          <thead>
            <tr className="text-left text-ink-muted">
              <th className="py-1 font-medium">
                <span className="sr-only">Details</span>
              </th>
              <th className="py-1 text-right font-medium">Paper</th>
              <th className="py-1 text-right font-medium">Backtest</th>
            </tr>
          </thead>
          <tbody>
            {h.checks.map((c) => (
              <tr key={c.label} className="border-t border-line">
                <td className="py-1">{c.label}</td>
                <td className={`num py-1 text-right ${CHECK_TONE[c.status]}`}>{c.live}</td>
                <td className="num py-1 text-right text-ink-muted">{c.expected}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  )
}

function Readiness({ card }: { card: Scorecard }) {
  const r = card.readiness
  return (
    <section>
      <h3 className="text-[11px] font-semibold uppercase tracking-[0.08em] text-ink-muted">
        Ready for real money? · {r.done} of {r.total}
      </h3>
      <ul className="mt-2 space-y-1">
        {r.items.map((item) => (
          <li key={item.label} className="flex items-start gap-2">
            {item.done ? (
              <CheckCircle2
                size={14}
                strokeWidth={2}
                className="mt-0.5 shrink-0 text-gain"
                aria-label="Done"
              />
            ) : (
              <Circle
                size={14}
                strokeWidth={1.75}
                className="mt-0.5 shrink-0 text-ink-muted"
                aria-label="Not yet"
              />
            )}
            <span>
              <span className="text-ink">{item.label}</span>
              <span className="block text-[12px] text-ink-muted">{item.detail}</span>
            </span>
          </li>
        ))}
      </ul>
      <p className="mt-2 text-[12px] text-ink-muted">
        A guide, not a requirement. You can move to real money whenever you choose.
      </p>
    </section>
  )
}

/** Report card, live health and readiness for one strategy. */
export function TrackRecord({ strategyId, version }: { strategyId: string; version: number }) {
  const card = useApi(() => api.scorecard(strategyId), [strategyId, version])
  return (
    <Panel
      title="Track record"
      description="How the strategy tested, whether paper trading matches the test, and how close it is to real-money ready."
    >
      {card.error ? (
        <ErrorState error={card.error} onRetry={card.reload} />
      ) : !card.data ? (
        <Loading />
      ) : (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          <Grade card={card.data} />
          <Health card={card.data} />
          <Readiness card={card.data} />
        </div>
      )}
    </Panel>
  )
}
