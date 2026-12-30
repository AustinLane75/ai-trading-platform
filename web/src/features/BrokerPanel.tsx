import { ExternalLink, PlugZap } from 'lucide-react'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { api, BROKER_CHANGED } from '../api/client'
import type { BrokerConnection } from '../api/client'
import { ErrorState, Loading } from '../components/ErrorState'
import { Panel, buttonClass, inputClass, linkClass, primaryButtonClass } from '../components/Panel'
import { useApi } from '../hooks/useApi'

const ALPACA_SIGNUP = 'https://app.alpaca.markets/signup'

const errorText = (err: unknown) => (err instanceof Error ? err.message : 'Something went wrong')

const announce = () => window.dispatchEvent(new Event(BROKER_CHANGED))

/** Connect, replace or disconnect the user's own Alpaca paper account. */
export function BrokerPanel() {
  const connection = useApi(() => api.brokerConnection())
  const [editing, setEditing] = useState(false)
  const [notice, setNotice] = useState<string | null>(null)

  let body
  if (connection.error) body = <ErrorState error={connection.error} onRetry={connection.reload} />
  else if (!connection.data) body = <Loading />
  else if (!connection.data.connected || editing)
    body = (
      <ConnectForm
        replacing={connection.data.connected}
        onCancel={connection.data.connected ? () => setEditing(false) : undefined}
        onDone={() => {
          setEditing(false)
          setNotice('Connected. Your balances and prices now come from this account.')
          connection.reload()
          announce()
        }}
      />
    )
  else
    body = (
      <Connected
        connection={connection.data}
        onReplace={() => {
          setNotice(null)
          setEditing(true)
        }}
        onDisconnected={(paused) => {
          setNotice(
            paused
              ? `Disconnected. ${paused} running ${paused === 1 ? 'strategy was' : 'strategies were'} paused.`
              : 'Disconnected.',
          )
          connection.reload()
          announce()
        }}
      />
    )

  return (
    <div id="alpaca" className="scroll-mt-4">
      <Panel
        title="Alpaca practice account"
        description="Where your strategies trade and where prices come from."
      >
        <div className="space-y-3 p-3">
          {notice && (
            <p role="status" className="border border-gain/50 bg-gain/10 px-3 py-2 text-ink">
              {notice}
            </p>
          )}
          {body}
        </div>
      </Panel>
    </div>
  )
}

function Connected({
  connection,
  onReplace,
  onDisconnected,
}: {
  connection: BrokerConnection
  onReplace: () => void
  onDisconnected: (paused: number) => void
}) {
  const [confirming, setConfirming] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  if (connection.source === 'server') {
    return (
      <div className="space-y-3">
        <p className="text-ink-muted">
          You’re the site owner, so LaneX is using the Alpaca keys from the server’s{' '}
          <code className="num text-ink">.env</code> file. You can connect an account here instead;
          it takes priority.
        </p>
        <button type="button" className={`${buttonClass} h-8 px-3`} onClick={onReplace}>
          Connect a different account
        </button>
      </div>
    )
  }

  async function disconnect() {
    setBusy(true)
    setError(null)
    try {
      const result = await api.disconnectBroker()
      onDisconnected(result.paused_strategies)
    } catch (err) {
      setError(errorText(err))
      setBusy(false)
    }
  }

  return (
    <div className="space-y-3">
      <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1">
        <dt className="text-ink-muted">Status</dt>
        <dd className="font-medium text-gain">Connected</dd>
        <dt className="text-ink-muted">Alpaca account</dt>
        <dd className="num">{connection.account_number}</dd>
        <dt className="text-ink-muted">Key ID</dt>
        <dd className="num">…{connection.key_hint}</dd>
      </dl>
      <p className="text-[12px] text-ink-muted">
        Your keys are stored encrypted and are never shown again, even to you.
      </p>
      {error && (
        <p role="alert" className="text-loss">
          {error}
        </p>
      )}
      {confirming ? (
        <div className="border border-loss/50 bg-loss/5 p-3">
          <p>
            Disconnect this account? Any running strategies are paused, because they can’t trade
            without it. Your positions at Alpaca stay as they are.
          </p>
          <div className="mt-2 flex gap-2">
            <button
              type="button"
              disabled={busy}
              className="h-7 border border-loss bg-loss px-3 font-medium text-on-fill hover:brightness-110 disabled:opacity-50"
              onClick={() => void disconnect()}
            >
              {busy ? 'Disconnecting…' : 'Disconnect'}
            </button>
            <button
              type="button"
              className={`${buttonClass} h-7 px-3`}
              onClick={() => setConfirming(false)}
            >
              Keep it
            </button>
          </div>
        </div>
      ) : (
        <div className="flex flex-wrap gap-2">
          <button type="button" className={`${buttonClass} h-8 px-3`} onClick={onReplace}>
            Replace keys
          </button>
          <button
            type="button"
            className={`${buttonClass} h-8 px-3`}
            onClick={() => setConfirming(true)}
          >
            Disconnect
          </button>
        </div>
      )}
    </div>
  )
}

function ConnectForm({
  replacing,
  onDone,
  onCancel,
}: {
  replacing: boolean
  onDone: () => void
  onCancel?: () => void
}) {
  const [keyId, setKeyId] = useState('')
  const [secret, setSecret] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function onSubmit(event: FormEvent) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await api.connectBroker(keyId.trim(), secret.trim())
      onDone()
    } catch (err) {
      setError(errorText(err))
      setBusy(false)
    }
  }

  return (
    <form onSubmit={onSubmit} className="space-y-3" aria-label="Connect Alpaca">
      {!replacing && (
        <>
          <p className="flex items-start gap-2">
            <PlugZap size={16} className="mt-0.5 shrink-0 text-accent" aria-hidden />
            <span>
              LaneX trades in your own free Alpaca <strong>paper</strong> account, with pretend
              money and real prices. It takes about five minutes to set up.
            </span>
          </p>
          <ol className="list-decimal space-y-1 pl-5 text-ink-muted">
            <li>
              Create a free account at{' '}
              <a className={linkClass} href={ALPACA_SIGNUP} target="_blank" rel="noreferrer">
                alpaca.markets
                <ExternalLink size={12} className="ml-0.5 inline" aria-hidden />
              </a>
              . You don’t need to fund it.
            </li>
            <li>
              In Alpaca’s dashboard, switch to <strong>Paper Trading</strong>.
            </li>
            <li>
              Under <strong>API Keys</strong>, choose Generate, then copy both the key ID and the
              secret into the boxes below.
            </li>
          </ol>
        </>
      )}
      <div className="grid gap-2 sm:grid-cols-2">
        <label className="flex flex-col gap-1">
          <span className="text-[12px] text-ink-muted">API key ID</span>
          <input
            className={`${inputClass} num h-8`}
            autoComplete="off"
            spellCheck={false}
            required
            value={keyId}
            onChange={(e) => setKeyId(e.target.value)}
          />
        </label>
        <label className="flex flex-col gap-1">
          <span className="text-[12px] text-ink-muted">Secret key</span>
          <input
            className={`${inputClass} num h-8`}
            type="password"
            autoComplete="off"
            spellCheck={false}
            required
            value={secret}
            onChange={(e) => setSecret(e.target.value)}
          />
        </label>
      </div>
      {error && (
        <p role="alert" className="text-loss">
          {error}
        </p>
      )}
      <div className="flex flex-wrap items-center gap-2">
        <button type="submit" disabled={busy} className={`${primaryButtonClass} h-8 px-4`}>
          {busy ? 'Checking with Alpaca…' : 'Connect'}
        </button>
        {onCancel && (
          <button type="button" className={`${buttonClass} h-8 px-3`} onClick={onCancel}>
            Cancel
          </button>
        )}
        <span className="text-[12px] text-ink-muted">
          We check the keys with Alpaca, then store them encrypted. Only paper keys work.
        </span>
      </div>
    </form>
  )
}
