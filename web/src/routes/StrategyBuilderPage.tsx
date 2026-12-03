import { Save, Sparkles } from 'lucide-react'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { ApiError, api } from '../api/client'
import type { StrategyConfig, StrategyDraft } from '../api/client'
import { ErrorState } from '../components/ErrorState'
import { PageHeader, Panel, buttonClass, linkClass, primaryButtonClass } from '../components/Panel'
import { FIELD_GROUPS } from '../features/strategyFields'
import { useApi } from '../hooks/useApi'

const EXAMPLES = [
  {
    label: 'Conservative',
    text: 'Conservative: buy dips in strong large caps, small losses, sell within two weeks.',
  },
  {
    label: 'Patient trend follower',
    text: 'Patient trend follower: hold winners up to two months, wider stop, fewer positions.',
  },
  {
    label: 'Deep pullbacks only',
    text: 'Only buy deep pullbacks, and get out quickly if the long-term trend breaks.',
  },
]

const DEFAULTS: Record<string, number | boolean> = {
  sma_fast: 50,
  sma_slow: 200,
  rsi_period: 14,
  rsi_entry_max: 40,
  require_macd_rising: true,
  min_down_days: 0,
  rsi_exit: 70,
  exit_below_sma_fast: false,
  exit_below_sma_slow: true,
  max_holding_days: 20,
  stop_atr_multiple: 2,
  risk_per_trade_pct: 1,
  max_positions: 5,
}

const show = (value: number | boolean | string) =>
  typeof value === 'boolean' ? (value ? 'On' : 'Off') : String(value)

export function StrategyBuilderPage() {
  const status = useApi(() => api.aiStatus())
  const [prompt, setPrompt] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<Error | null>(null)
  const [draft, setDraft] = useState<StrategyDraft | null>(null)
  const [saved, setSaved] = useState<string | null>(null)

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    setBusy(true)
    setError(null)
    setSaved(null)
    try {
      setDraft(await api.draftStrategy(prompt.trim()))
    } catch (err) {
      setError(err instanceof Error ? err : new Error('Something went wrong'))
    } finally {
      setBusy(false)
      status.reload()
    }
  }

  const save = async () => {
    if (!draft) return
    setBusy(true)
    try {
      const strategy = await api.createStrategy(draft.name, draft.config, 'ai')
      setSaved(strategy.name)
    } catch (err) {
      setError(err instanceof Error ? err : new Error('Something went wrong'))
    } finally {
      setBusy(false)
    }
  }

  const s = status.data
  const outOfRequests = s != null && s.used_today >= s.daily_limit

  return (
    <div className="mx-auto max-w-[1100px] space-y-3">
      <PageHeader
        title="AI Strategy Builder"
        subtitle="Describe how you want to trade. The AI drafts settings; you review, backtest and decide."
        action={
          s?.configured ? (
            <span className="text-ink-muted">
              {s.model} · <span className="num">{s.used_today}</span> of{' '}
              <span className="num">{s.daily_limit}</span> AI requests today
            </span>
          ) : null
        }
      />
      {s && !s.configured ? (
        <ErrorState error={new ApiError(503, '', 'ai_not_configured')} />
      ) : null}
      <Panel title="Describe your strategy">
        <form onSubmit={submit} className="space-y-2">
          <textarea
            aria-label="Strategy description"
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            rows={4}
            maxLength={2000}
            placeholder="For example: buy pullbacks in strong stocks, risk half a percent per trade, sell within ten trading days."
            className="w-full resize-y border border-line-strong bg-panel p-2 text-ink outline-none focus:border-accent"
          />
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="submit"
              disabled={busy || prompt.trim().length < 10 || outOfRequests || !s?.configured}
              className={`${primaryButtonClass} inline-flex items-center gap-1`}
            >
              <Sparkles size={13} strokeWidth={1.75} aria-hidden />
              {busy ? 'Drafting…' : 'Draft strategy'}
            </button>
            <span className="text-ink-muted">Try:</span>
            {EXAMPLES.map((example) => (
              <button
                key={example.label}
                type="button"
                onClick={() => setPrompt(example.text)}
                className={`${linkClass} text-left`}
              >
                {example.label}
              </button>
            ))}
          </div>
          {outOfRequests && (
            <p className="text-paper">Daily AI limit reached. It resets at midnight ET.</p>
          )}
        </form>
      </Panel>
      {error && <ErrorState error={error} />}
      {draft && (
        <Panel
          title={`Draft · ${draft.name}`}
          action={<span className="text-[11px] text-ink-muted">Drafted by {draft.model}</span>}
        >
          <p className="mb-2">{draft.summary}</p>
          {draft.unsupported.length > 0 && (
            <div className="mb-2 border border-line border-l-2 border-l-paper bg-panel-2 px-3 py-2">
              <p className="font-medium">Not possible with this strategy template</p>
              <ul className="list-disc pl-5 text-ink-muted">
                {draft.unsupported.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            </div>
          )}
          <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
            {FIELD_GROUPS.map((group) => (
              <div key={group.title}>
                <p className="mb-1 text-[11px] font-semibold uppercase tracking-[0.08em] text-ink-muted">
                  {group.title}
                </p>
                <dl className="divide-y divide-line border border-line">
                  {group.fields.map((f) => {
                    const value = draft.config[f.key as keyof StrategyConfig]
                    const changed = value !== DEFAULTS[f.key]
                    return (
                      <div key={f.key} className="flex justify-between gap-2 px-2 py-1">
                        <dt>{f.label}</dt>
                        <dd className={`num ${changed ? 'font-semibold text-accent' : ''}`}>
                          {show(value)}
                          {changed && (
                            <span className="ml-1 font-normal text-ink-muted">
                              (default {show(DEFAULTS[f.key])})
                            </span>
                          )}
                        </dd>
                      </div>
                    )
                  })}
                </dl>
              </div>
            ))}
          </div>
          {draft.reasoning.length > 0 && (
            <>
              <p className="mt-3 text-[11px] font-semibold uppercase tracking-[0.08em] text-ink-muted">
                Why these settings
              </p>
              <ul className="mt-1 list-disc space-y-0.5 pl-5">
                {draft.reasoning.map((r) => (
                  <li key={r}>{r}</li>
                ))}
              </ul>
            </>
          )}
          <div className="mt-3 flex flex-wrap items-center gap-3 border-t border-line pt-3">
            {saved ? (
              <p>
                Saved “{saved}” as a draft. Next:{' '}
                <Link to="/backtesting" className={linkClass}>
                  backtest it
                </Link>
                , then review and activate it on{' '}
                <Link to="/strategies" className={linkClass}>
                  Strategies
                </Link>
                .
              </p>
            ) : (
              <>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void save()}
                  className={`${primaryButtonClass} inline-flex items-center gap-1`}
                >
                  <Save size={13} strokeWidth={1.75} aria-hidden />
                  Save as draft strategy
                </button>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => setDraft(null)}
                  className={buttonClass}
                >
                  Discard
                </button>
                <span className="text-ink-muted">
                  Drafts never trade. You backtest and activate them yourself.
                </span>
              </>
            )}
          </div>
        </Panel>
      )}
    </div>
  )
}
