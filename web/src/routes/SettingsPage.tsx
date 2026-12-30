import { OctagonX, Play, Save } from 'lucide-react'
import { useState } from 'react'
import { api } from '../api/client'
import type { RiskLimits, RiskSettings } from '../api/client'
import { ErrorState, Loading } from '../components/ErrorState'
import { NumberInput } from '../components/NumberInput'
import { PageHeader, Panel, buttonClass, primaryButtonClass } from '../components/Panel'
import {
  ChangePasswordPanel,
  DeleteAccountPanel,
  SignInActivityPanel,
} from '../features/AccountPanels'
import { BrokerPanel } from '../features/BrokerPanel'
import { WaitlistPanel } from '../features/WaitlistPanel'
import { useApi } from '../hooks/useApi'

type Message = { tone: 'ok' | 'error'; text: string } | null

const LIMIT_FIELDS: {
  key: keyof RiskLimits
  label: string
  hint: string
  min: number
  max: number
  step: number
  suffix: string
}[] = [
  {
    key: 'max_position_pct',
    label: 'Largest single position',
    hint: 'No one buy may be worth more than this share of equity.',
    min: 1,
    max: 25,
    step: 0.5,
    suffix: '% of equity',
  },
  {
    key: 'max_exposure_pct',
    label: 'Total invested',
    hint: 'All positions together. Capped at 100%: the app never uses margin.',
    min: 10,
    max: 100,
    step: 5,
    suffix: '% of equity',
  },
  {
    key: 'max_daily_loss_pct',
    label: 'Daily loss limit',
    hint: "Once the account is down this much since yesterday's close, no new buys until tomorrow.",
    min: 0.5,
    max: 10,
    step: 0.5,
    suffix: '% of equity',
  },
  {
    key: 'max_open_positions',
    label: 'Open positions',
    hint: 'Most symbols held at once across the whole account.',
    min: 1,
    max: 50,
    step: 1,
    suffix: 'positions',
  },
]

const errorText = (err: unknown) => (err instanceof Error ? err.message : 'Something went wrong')

export function SettingsPage() {
  const settings = useApi(() => api.riskSettings())
  const [message, setMessage] = useState<Message>(null)

  return (
    <div className="mx-auto max-w-[1000px] space-y-3">
      <PageHeader
        title="Settings"
        subtitle="Your practice account, safety limits and sign-in. Strategies and the AI can't change these."
      />
      <BrokerPanel />
      {message && (
        <p role="status" className={message.tone === 'ok' ? 'text-ink-muted' : 'text-loss'}>
          {message.text}
        </p>
      )}
      {settings.error ? (
        <ErrorState error={settings.error} onRetry={settings.reload} />
      ) : !settings.data ? (
        <Loading />
      ) : (
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
          <KillSwitch
            settings={settings.data}
            onDone={(text) => {
              setMessage({ tone: 'ok', text })
              settings.reload()
            }}
            onError={(text) => setMessage({ tone: 'error', text })}
          />
          <LimitsForm
            key={JSON.stringify(settings.data)}
            settings={settings.data}
            onDone={(text) => {
              setMessage({ tone: 'ok', text })
              settings.reload()
            }}
            onError={(text) => setMessage({ tone: 'error', text })}
          />
        </div>
      )}
      <h2 className="pt-3 text-[13px] font-semibold uppercase tracking-[0.08em] text-ink-muted">
        Your account
      </h2>
      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
        <ChangePasswordPanel />
        <DeleteAccountPanel />
      </div>
      <SignInActivityPanel />
      <WaitlistPanel />
    </div>
  )
}

function LimitsForm({
  settings,
  onDone,
  onError,
}: {
  settings: RiskSettings
  onDone: (text: string) => void
  onError: (text: string) => void
}) {
  const [limits, setLimits] = useState<RiskLimits>({
    max_position_pct: settings.max_position_pct,
    max_exposure_pct: settings.max_exposure_pct,
    max_daily_loss_pct: settings.max_daily_loss_pct,
    max_open_positions: settings.max_open_positions,
  })
  const [busy, setBusy] = useState(false)
  const dirty = LIMIT_FIELDS.some((f) => limits[f.key] !== settings[f.key])
  const invalid = LIMIT_FIELDS.find(
    (f) => !Number.isFinite(limits[f.key]) || limits[f.key] < f.min || limits[f.key] > f.max,
  )

  const save = async () => {
    setBusy(true)
    try {
      await api.updateRiskSettings(limits)
      onDone('Risk limits saved. They apply to the next order.')
    } catch (err) {
      onError(errorText(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Panel
      title="Risk limits"
      description="Safety rules checked before every buy. If an order breaks one, it is blocked."
      flush
    >
      <div className="divide-y divide-line">
        {LIMIT_FIELDS.map((f) => (
          <label key={f.key} className="flex items-center justify-between gap-3 px-3 py-2">
            <span>
              <span className="block">{f.label}</span>
              <span className="block text-[12px] text-ink-muted">{f.hint}</span>
            </span>
            <span className="flex shrink-0 items-center gap-1">
              <NumberInput
                label={f.label}
                min={f.min}
                max={f.max}
                step={f.step}
                value={limits[f.key]}
                onChange={(v) => setLimits({ ...limits, [f.key]: v })}
              />
              <span className="w-20 text-[11px] text-ink-muted">{f.suffix}</span>
            </span>
          </label>
        ))}
      </div>
      <div className="flex items-center gap-2 border-t border-line px-3 py-2">
        <button
          type="button"
          disabled={busy || !dirty || invalid != null}
          onClick={() => void save()}
          className={`${primaryButtonClass} inline-flex items-center gap-1`}
        >
          <Save size={13} strokeWidth={1.75} aria-hidden />
          Save limits
        </button>
        {invalid && (
          <span className="text-loss">
            {invalid.label} must be between {invalid.min} and {invalid.max}.
          </span>
        )}
      </div>
    </Panel>
  )
}

function KillSwitch({
  settings,
  onDone,
  onError,
}: {
  settings: RiskSettings
  onDone: (text: string) => void
  onError: (text: string) => void
}) {
  const [confirming, setConfirming] = useState(false)
  const [closeAll, setCloseAll] = useState(false)
  const [busy, setBusy] = useState(false)
  const halted = !settings.trading_enabled

  const flip = async (engaged: boolean) => {
    setBusy(true)
    try {
      const result = await api.killSwitch(engaged, engaged && closeAll)
      setConfirming(false)
      setCloseAll(false)
      onDone(
        engaged
          ? `Trading stopped. ${result.orders_cancelled} unfilled buy order(s) cancelled` +
              (closeAll ? `, ${result.positions_closed} position(s) sent to close.` : '.')
          : 'Trading resumed. Active strategies can buy again from the next run.',
      )
    } catch (err) {
      onError(errorText(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Panel
      title="Kill switch"
      info="killSwitch"
      className={halted ? 'border-l-2 border-l-loss' : ''}
    >
      <p className="mb-2">
        Status:{' '}
        {halted ? (
          <span className="font-semibold text-loss">Trading stopped</span>
        ) : (
          <span className="font-semibold text-gain">Trading allowed</span>
        )}
      </p>
      <p className="mb-3 text-ink-muted">
        Stopping blocks every new buy and cancels unfilled buy orders. Stop-loss orders stay in
        place so anything you hold is still protected.
      </p>
      {halted ? (
        <button
          type="button"
          disabled={busy}
          onClick={() => void flip(false)}
          className={`${buttonClass} inline-flex items-center gap-1`}
        >
          <Play size={13} strokeWidth={1.75} aria-hidden />
          Resume trading
        </button>
      ) : !confirming ? (
        <button
          type="button"
          onClick={() => setConfirming(true)}
          className="inline-flex h-7 items-center gap-1 border border-loss bg-loss px-3 font-medium text-on-fill hover:brightness-110"
        >
          <OctagonX size={13} strokeWidth={1.75} aria-hidden />
          Stop all trading
        </button>
      ) : (
        <div className="space-y-2 border border-line bg-panel-2 p-2">
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={closeAll}
              onChange={(e) => setCloseAll(e.target.checked)}
              className="accent-[var(--loss)]"
            />
            Also sell every position in the paper account now
          </label>
          <div className="flex gap-2">
            <button
              type="button"
              disabled={busy}
              onClick={() => void flip(true)}
              className="h-7 border border-loss bg-loss px-3 font-medium text-on-fill hover:brightness-110 disabled:opacity-50"
            >
              Confirm stop
            </button>
            <button type="button" onClick={() => setConfirming(false)} className={buttonClass}>
              Cancel
            </button>
          </div>
        </div>
      )}
    </Panel>
  )
}
