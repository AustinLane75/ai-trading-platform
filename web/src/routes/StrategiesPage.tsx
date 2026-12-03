import { Eye, Pause, Play, Plus, Save, Sparkles } from 'lucide-react'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { api } from '../api/client'
import type {
  Decision,
  Explanation,
  PreviewResult,
  Strategy,
  StrategyConfig,
  StrategyPosition,
} from '../api/client'
import { ErrorState, Loading } from '../components/ErrorState'
import { GradeBadge } from '../components/GradeBadge'
import { InfoTip } from '../components/InfoTip'
import { NumberInput } from '../components/NumberInput'
import {
  PageHeader,
  Panel,
  buttonClass,
  inputClass,
  linkClass,
  primaryButtonClass,
} from '../components/Panel'
import { Table } from '../components/Table'
import type { Column } from '../components/Table'
import { StatusText } from '../features/StatusText'
import { TrackRecord } from '../features/TrackRecord'
import { HEALTH } from '../features/health'
import { FIELD_GROUPS, validate } from '../features/strategyFields'
import { useApi } from '../hooks/useApi'
import { dateTime, money, num, tradingDay } from '../lib/format'

type Message = { tone: 'ok' | 'error'; text: string } | null

const errorText = (err: unknown) => (err instanceof Error ? err.message : 'Something went wrong')

export function StrategiesPage() {
  const strategies = useApi(() => api.strategies())
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [newName, setNewName] = useState('')
  const [message, setMessage] = useState<Message>(null)
  const [refreshes, setRefreshes] = useState(0)
  const list = strategies.data ?? []
  const selected = list.find((s) => s.id === selectedId) ?? list[0] ?? null
  const id = selected?.id ?? null
  const positions = useApi(
    () => (id ? api.strategyPositions(id) : Promise.resolve([])),
    [id, refreshes],
  )
  const decisions = useApi(() => (id ? api.decisions(id) : Promise.resolve([])), [id, refreshes])
  const scorecards = useApi(() => api.scorecards(), [refreshes])
  const cards = new Map((scorecards.data ?? []).map((c) => [c.strategy_id, c]))

  const changed = (strategy: Strategy, text: string) => {
    setSelectedId(strategy.id)
    setMessage({ tone: 'ok', text })
    strategies.reload()
    setRefreshes((n) => n + 1)
  }

  const create = async (event: FormEvent) => {
    event.preventDefault()
    const name = newName.trim() || 'Trend pullback'
    try {
      const strategy = await api.createStrategy(name)
      setNewName('')
      changed(strategy, `Created “${name}” as a draft. Review the rules, then activate it.`)
    } catch (err) {
      setMessage({ tone: 'error', text: errorText(err) })
    }
  }

  const columns: Column<Strategy>[] = [
    { header: 'Name', cell: (s) => <span className="font-semibold">{s.name}</span> },
    { header: 'Status', cell: (s) => <StatusText status={s.status} /> },
    {
      header: 'Grade',
      cell: (s) => {
        const g = cards.get(s.id)?.report_card?.grade
        return g ? <GradeBadge grade={g} size="sm" /> : <span className="text-ink-muted">—</span>
      },
    },
    {
      header: 'Health',
      cell: (s) => {
        const h = cards.get(s.id)?.health.status
        return h ? <span className={HEALTH[h].tone}>{HEALTH[h].word}</span> : '—'
      },
    },
    { header: 'Version', cell: (s) => `v${s.version}`, align: 'right' },
    { header: 'Updated', cell: (s) => dateTime(s.updated_at), align: 'right' },
  ]

  return (
    <div className="mx-auto max-w-[1400px] space-y-3">
      <PageHeader
        title="Strategies"
        subtitle="Rules that buy and sell for you. Checked after each close; orders go out after the next open."
        action={
          <form onSubmit={create} className="flex items-center gap-1">
            <input
              aria-label="New strategy name"
              placeholder="Name"
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              className={`${inputClass} w-44`}
              maxLength={80}
            />
            <button
              type="submit"
              className={`${primaryButtonClass} inline-flex items-center gap-1`}
            >
              <Plus size={13} strokeWidth={1.75} aria-hidden />
              New strategy
            </button>
          </form>
        }
      />
      {message && (
        <p role="status" className={message.tone === 'ok' ? 'text-ink-muted' : 'text-loss'}>
          {message.text}
        </p>
      )}
      {strategies.error ? (
        <ErrorState error={strategies.error} onRetry={strategies.reload} />
      ) : !strategies.data ? (
        <Loading />
      ) : (
        <>
          <div className="grid grid-cols-1 gap-3 xl:grid-cols-5">
            <Panel
              className="xl:col-span-2"
              title={`Strategies (${list.length})`}
              description="Click one to see and edit its rules. Drafts never trade until you activate them."
              flush
            >
              <Table
                columns={columns}
                rows={list}
                rowKey={(s) => s.id}
                selectedKey={id}
                onRowClick={(s) => setSelectedId(s.id)}
                empty="No strategies yet. Create one above; it starts as a draft and never trades until you activate it."
              />
            </Panel>
            {selected && (
              <StrategyEditor
                key={`${selected.id}-${selected.version}-${selected.status}`}
                strategy={selected}
                onChanged={changed}
                onError={(text) => setMessage({ tone: 'error', text })}
              />
            )}
          </div>
          {selected && (
            <>
              <TrackRecord strategyId={selected.id} version={selected.version + refreshes} />
              <Panel
                title="Positions"
                description="Stocks this strategy bought, each protected by its own stop-loss."
                flush
              >
                {positions.error ? (
                  <ErrorState error={positions.error} />
                ) : positions.data ? (
                  <Table
                    columns={positionColumns}
                    rows={positions.data}
                    rowKey={(p) => p.id}
                    empty="This strategy hasn't opened any positions."
                  />
                ) : (
                  <Loading />
                )}
              </Panel>
              <Panel
                title="Decision log"
                description="Every buy or sell signal and what happened to it. Click Explain for a plain-English reason."
                flush
              >
                {decisions.error ? (
                  <ErrorState error={decisions.error} />
                ) : decisions.data ? (
                  <DecisionLog decisions={decisions.data} />
                ) : (
                  <Loading />
                )}
              </Panel>
            </>
          )}
        </>
      )}
    </div>
  )
}

function StrategyEditor({
  strategy,
  onChanged,
  onError,
}: {
  strategy: Strategy
  onChanged: (strategy: Strategy, message: string) => void
  onError: (message: string) => void
}) {
  const [name, setName] = useState(strategy.name)
  const [config, setConfig] = useState<StrategyConfig>(strategy.config)
  const [busy, setBusy] = useState(false)
  const [preview, setPreview] = useState<PreviewResult | null>(null)
  const dirty =
    name.trim() !== strategy.name || JSON.stringify(config) !== JSON.stringify(strategy.config)
  const invalid = validate(config)

  async function run(action: () => Promise<void>) {
    setBusy(true)
    try {
      await action()
    } catch (err) {
      onError(errorText(err))
    } finally {
      setBusy(false)
    }
  }

  const save = () =>
    run(async () => {
      const saved = await api.updateStrategy(strategy.id, { name: name.trim(), config })
      onChanged(
        saved,
        saved.version > strategy.version
          ? `Saved as version ${saved.version}. Past decisions keep the version they used.`
          : 'Saved.',
      )
    })

  const setStatus = (action: 'activate' | 'pause' | 'retire', text: string) =>
    run(async () => onChanged(await api.setStrategyStatus(strategy.id, action), text))

  const runPreview = () => run(async () => setPreview(await api.previewStrategy(config)))

  const editable = strategy.status !== 'retired'

  return (
    <Panel
      className="xl:col-span-3"
      title={`${strategy.name} · v${strategy.version}`}
      action={
        <div className="flex items-center gap-1">
          {(strategy.status === 'draft' || strategy.status === 'paused') && (
            <button
              type="button"
              disabled={busy || dirty}
              title={dirty ? 'Save your changes first' : undefined}
              onClick={() =>
                void setStatus(
                  'activate',
                  `“${strategy.name}” is active. It's checked after today's close.`,
                )
              }
              className={`${primaryButtonClass} inline-flex h-6 items-center gap-1 text-[12px]`}
            >
              <Play size={12} strokeWidth={1.75} aria-hidden />
              Activate
            </button>
          )}
          {strategy.status === 'active' && (
            <button
              type="button"
              disabled={busy}
              onClick={() =>
                void setStatus(
                  'pause',
                  'Paused. No new buys; open positions keep their stops and exit rules.',
                )
              }
              className={`${buttonClass} inline-flex h-6 items-center gap-1 text-[12px]`}
            >
              <Pause size={12} strokeWidth={1.75} aria-hidden />
              Pause
            </button>
          )}
          {strategy.status !== 'retired' && strategy.status !== 'active' && (
            <button
              type="button"
              disabled={busy}
              onClick={() => void setStatus('retire', `Retired “${strategy.name}”.`)}
              className={`${buttonClass} h-6 text-[12px]`}
            >
              Retire
            </button>
          )}
        </div>
      }
    >
      <div className="mb-3 flex items-center gap-3">
        <label className="flex items-center gap-2">
          <span className="text-ink-muted">Name</span>
          <input
            value={name}
            disabled={!editable}
            onChange={(e) => setName(e.target.value)}
            className={`${inputClass} w-56`}
            maxLength={80}
          />
        </label>
        <span className="text-ink-muted">
          Status: <StatusText status={strategy.status} />
        </span>
      </div>
      <div className="grid grid-cols-1 gap-x-6 gap-y-3 md:grid-cols-3">
        {FIELD_GROUPS.map((group) => (
          <fieldset key={group.title} disabled={!editable} className="min-w-0">
            <legend className="mb-1 text-[11px] font-semibold uppercase tracking-[0.08em] text-ink-muted">
              {group.title}
            </legend>
            <div className="divide-y divide-line border border-line">
              {group.fields.map((f) => (
                <div key={f.key} className="flex items-center justify-between gap-2 px-2 py-1">
                  <span className="flex min-w-0 flex-1 items-center gap-1">
                    <label htmlFor={`field-${f.key}`} className="leading-tight">
                      {f.label}
                    </label>
                    <InfoTip text={f.hint} label={`About ${f.label}`} />
                  </span>
                  {f.kind === 'toggle' ? (
                    <input
                      id={`field-${f.key}`}
                      type="checkbox"
                      checked={config[f.key] as boolean}
                      onChange={(e) => setConfig({ ...config, [f.key]: e.target.checked })}
                      className="accent-[var(--accent)]"
                    />
                  ) : (
                    <span className="flex shrink-0 items-center gap-1">
                      <NumberInput
                        id={`field-${f.key}`}
                        label={f.label}
                        min={f.min}
                        max={f.max}
                        step={f.step}
                        value={config[f.key] as number}
                        onChange={(v) => setConfig({ ...config, [f.key]: v })}
                      />
                      {/* Always present, so every box lines up in one column. */}
                      <span className="w-[3.75rem] text-[11px] leading-tight text-ink-muted">
                        {f.suffix ?? ''}
                      </span>
                    </span>
                  )}
                </div>
              ))}
            </div>
          </fieldset>
        ))}
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-2">
        {editable && (
          <button
            type="button"
            disabled={busy || !dirty || invalid != null}
            onClick={() => void save()}
            className={`${primaryButtonClass} inline-flex items-center gap-1`}
          >
            <Save size={13} strokeWidth={1.75} aria-hidden />
            Save
          </button>
        )}
        <button
          type="button"
          disabled={busy || invalid != null}
          onClick={() => void runPreview()}
          className={`${buttonClass} inline-flex items-center gap-1`}
        >
          <Eye size={13} strokeWidth={1.75} aria-hidden />
          Preview signals
        </button>
        {invalid ? (
          <span className="text-loss">{invalid}</span>
        ) : (
          <span className="text-ink-muted">
            Buys when price is above the {config.sma_slow}-day average, the {config.sma_fast}-day is
            above the {config.sma_slow}-day, and RSI dips under {config.rsi_entry_max}.
          </span>
        )}
      </div>
      {preview && <PreviewBox preview={preview} />}
    </Panel>
  )
}

function PreviewBox({ preview }: { preview: PreviewResult }) {
  return (
    <div className="mt-3 border border-line bg-panel-2 px-3 py-2">
      <p className="font-medium">
        Dry run on the latest bars: {preview.signals.length} buy signal
        {preview.signals.length === 1 ? '' : 's'} across {preview.symbols_checked} watchlist
        symbols. Nothing was ordered.
      </p>
      {preview.signals.map((s) => (
        <p key={s.symbol} className="mt-1">
          <span className="num font-semibold">{s.symbol}</span>{' '}
          <span className="num">{money(s.price)}</span>{' '}
          <span className="text-ink-muted">({tradingDay(s.as_of)})</span>
          <span className="text-ink-muted"> · {s.reasons.join(' · ')}</span>
        </p>
      ))}
      {preview.symbols_without_data.length > 0 && (
        <p className="mt-1 text-ink-muted">
          No price history for {preview.symbols_without_data.join(', ')}. Use “Sync prices” on the
          Scanner.
        </p>
      )}
    </div>
  )
}

const positionColumns: Column<StrategyPosition>[] = [
  { header: 'Symbol', cell: (p) => <span className="font-semibold">{p.symbol}</span> },
  { header: 'Status', cell: (p) => <StatusText status={p.status} /> },
  { header: 'Shares', cell: (p) => num(p.qty, 0), align: 'right' },
  { header: 'Bought at', cell: (p) => money(p.entry_price), align: 'right' },
  { header: 'Bought on', cell: (p) => tradingDay(p.entry_date), align: 'right' },
  { header: 'Stop-loss', info: 'stopLoss', cell: (p) => money(p.stop_price), align: 'right' },
  { header: 'Sold at', cell: (p) => money(p.exit_price), align: 'right' },
  {
    header: 'Why it sold',
    cell: (p) => <span className="text-ink-muted">{p.exit_reason ?? '—'}</span>,
  },
]

function DecisionLog({ decisions }: { decisions: Decision[] }) {
  const [explained, setExplained] = useState<Record<string, Explanation | string>>({})
  const [loading, setLoading] = useState<string | null>(null)

  const explain = async (id: string) => {
    setLoading(id)
    try {
      const result = await api.explainDecision(id)
      setExplained((prev) => ({ ...prev, [id]: result }))
    } catch (err) {
      const text = err instanceof Error ? err.message : 'Something went wrong'
      setExplained((prev) => ({ ...prev, [id]: text }))
    } finally {
      setLoading(null)
    }
  }

  const columns: Column<Decision>[] = [
    ...decisionColumns,
    {
      header: '',
      cell: (d) => (
        <button
          type="button"
          disabled={loading === d.id || d.id in explained}
          onClick={() => void explain(d.id)}
          title="Plain-English explanation from the AI (one request, then saved)"
          className={`${linkClass} inline-flex items-center gap-1 disabled:text-ink-muted disabled:no-underline`}
        >
          <Sparkles size={12} strokeWidth={1.75} aria-hidden />
          {loading === d.id ? 'Explaining…' : 'Explain'}
        </button>
      ),
      align: 'right',
    },
  ]
  const shown = decisions.filter((d) => explained[d.id])

  return (
    <>
      <Table
        columns={columns}
        rows={decisions}
        rowKey={(d) => d.id}
        empty="No signals yet. Active strategies are checked each weekday at 4:30 PM ET."
      />
      {shown.map((d) => {
        const e = explained[d.id]
        return (
          <div key={d.id} className="border-t border-line bg-panel-2 px-3 py-2">
            <p className="text-[11px] font-semibold uppercase tracking-[0.08em] text-ink-muted">
              {d.symbol} · {tradingDay(d.as_of)} · AI explanation
            </p>
            {typeof e === 'string' ? (
              <p className="text-loss">{e}</p>
            ) : (
              <>
                <p className="mt-0.5">{e.summary}</p>
                {e.points.length > 0 && (
                  <ul className="mt-1 list-disc pl-5 text-ink-muted">
                    {e.points.map((point) => (
                      <li key={point}>{point}</li>
                    ))}
                  </ul>
                )}
              </>
            )}
          </div>
        )
      })}
    </>
  )
}

const decisionColumns: Column<Decision>[] = [
  { header: 'Signal date', info: 'signalDate', cell: (d) => tradingDay(d.as_of) },
  { header: 'Symbol', cell: (d) => <span className="font-semibold">{d.symbol}</span> },
  {
    header: 'Action',
    cell: (d) => (
      <span className={d.action === 'buy' ? 'text-gain' : 'text-loss'}>
        {d.action === 'buy' ? 'Buy' : 'Sell'}
      </span>
    ),
  },
  { header: 'Shares', cell: (d) => num(d.qty, 0), align: 'right' },
  { header: 'Price', cell: (d) => money(d.price), align: 'right' },
  { header: 'Status', info: 'decisionStatus', cell: (d) => <StatusText status={d.status} /> },
  {
    header: 'Why',
    cell: (d) => (
      <span className="block min-w-[320px] whitespace-normal py-1">
        {d.reasons.join(' · ')}
        {d.risk_reasons.length > 0 && (
          <span className={`block ${d.status === 'rejected' ? 'text-loss' : 'text-ink-muted'}`}>
            {d.status === 'rejected' ? 'Risk engine: ' : ''}
            {d.risk_reasons.join(' · ')}
          </span>
        )}
      </span>
    ),
  },
]
