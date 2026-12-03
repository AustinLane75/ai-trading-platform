import { Check, Minus, X } from 'lucide-react'
import type { ReportCard } from '../api/client'
import { GradeBadge } from '../components/GradeBadge'
import { Panel } from '../components/Panel'

const MARK = {
  pass: { icon: Check, tone: 'text-gain', word: 'Passed' },
  partial: { icon: Minus, tone: 'text-paper', word: 'Partly' },
  fail: { icon: X, tone: 'text-loss', word: 'Failed' },
} as const

/** The A to F grade with the five checks behind it. */
export function ReportCardView({ card }: { card: ReportCard }) {
  return (
    <div>
      <div className="flex items-center gap-3">
        <GradeBadge grade={card.grade} size="lg" />
        <div>
          <p className="text-[15px] font-medium text-ink">{card.summary}</p>
          <p className="text-[12px] text-ink-muted">Score {card.score} of 100</p>
        </div>
      </div>
      <ul className="mt-3 divide-y divide-line border-y border-line">
        {card.checks.map((c) => {
          const m = MARK[c.mark]
          const Icon = m.icon
          return (
            <li key={c.key} className="flex items-start gap-2 py-1.5">
              <Icon
                size={14}
                strokeWidth={2}
                className={`mt-0.5 shrink-0 ${m.tone}`}
                aria-label={m.word}
              />
              <div className="min-w-0 flex-1">
                <p className="text-ink">{c.label}</p>
                <p className="text-[12px] text-ink-muted">{c.detail}</p>
              </div>
              <span className="num text-[12px] text-ink-muted">
                {c.points}/{c.max_points}
              </span>
            </li>
          )
        })}
      </ul>
    </div>
  )
}

export function ReportCardPanel({
  card,
  className = '',
}: {
  card: ReportCard
  className?: string
}) {
  return (
    <Panel
      className={className}
      title="Report card"
      description="Grades the backtest on what matters before you trust it."
    >
      <ReportCardView card={card} />
    </Panel>
  )
}
