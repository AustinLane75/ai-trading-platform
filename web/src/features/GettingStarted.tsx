import { Check, X } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api/client'
import { Panel, linkClass } from '../components/Panel'
import { useApi } from '../hooks/useApi'

const DISMISSED_KEY = 'atp.getting_started.dismissed'

interface Step {
  title: string
  body: string
  done: boolean
  to?: string
  action?: string
}

/** A four-step checklist for new users, shown on the Dashboard until it's done or dismissed. */
export function GettingStarted() {
  const [dismissed, setDismissed] = useState(() => localStorage.getItem(DISMISSED_KEY) === '1')
  const broker = useApi(() => api.brokerConnection())
  const strategies = useApi(() => api.strategies())
  const backtests = useApi(() => api.backtests())

  if (dismissed || !broker.data || !strategies.data || !backtests.data) return null

  const steps: Step[] = [
    {
      title: 'Connect your practice account',
      body: 'Connect your own free Alpaca paper-trading account. It takes about five minutes, and no real money is involved.',
      done: broker.data.connected,
      to: '/settings#alpaca',
      action: 'Connect it in Settings',
    },
    {
      title: 'Build your first strategy',
      body: 'Describe an idea in plain English and the AI turns it into rules, or start from the built-in strategy.',
      done: strategies.data.length > 0,
      to: '/strategy-builder',
      action: 'Open the Strategy Builder',
    },
    {
      title: 'Test it on past prices',
      body: 'Run a backtest to get its report card and see how it did against the S&P 500.',
      done: backtests.data.length > 0,
      to: '/backtesting',
      action: 'Run a backtest',
    },
    {
      title: 'Switch it on',
      body: 'Activate the strategy and it trades your paper account during market hours, within your safety limits.',
      done: strategies.data.some((s) => s.status === 'active'),
      to: '/strategies',
      action: 'Go to Strategies',
    },
  ]
  const doneCount = steps.filter((s) => s.done).length
  if (doneCount === steps.length) return null
  const next = steps.findIndex((s) => !s.done)

  return (
    <Panel
      title="Getting started"
      description={`${doneCount} of ${steps.length} done. Four steps to your first strategy running on paper.`}
      action={
        <button
          type="button"
          aria-label="Hide getting started"
          title="Hide"
          className="grid h-6 w-6 place-items-center text-ink-muted hover:text-ink"
          onClick={() => {
            localStorage.setItem(DISMISSED_KEY, '1')
            setDismissed(true)
          }}
        >
          <X size={14} aria-hidden />
        </button>
      }
      flush
    >
      <ol className="grid divide-y divide-line md:grid-cols-4 md:divide-x md:divide-y-0">
        {steps.map((step, i) => (
          <li key={step.title} className={`p-3 ${i === next ? 'bg-accent/5' : ''}`}>
            <div className="flex items-center gap-2">
              <span
                className={`grid h-5 w-5 shrink-0 place-items-center border text-[11px] font-semibold ${
                  step.done
                    ? 'border-gain bg-gain text-on-fill'
                    : i === next
                      ? 'border-accent text-accent'
                      : 'border-line-strong text-ink-muted'
                }`}
                aria-hidden
              >
                {step.done ? <Check size={12} strokeWidth={3} /> : i + 1}
              </span>
              <span className={`font-medium ${step.done ? 'text-ink-muted line-through' : ''}`}>
                {step.title}
              </span>
              <span className="sr-only">{step.done ? '(done)' : '(to do)'}</span>
            </div>
            <p className="mt-1.5 text-[12px] leading-relaxed text-ink-muted">{step.body}</p>
            {!step.done && step.to && i === next && (
              <Link to={step.to} className={`${linkClass} mt-1.5 inline-block text-[12px]`}>
                {step.action} →
              </Link>
            )}
          </li>
        ))}
      </ol>
    </Panel>
  )
}
