import { useEffect } from 'react'
import { ApiError, api } from '../api/client'
import { useApi } from '../hooks/useApi'
import { marketTime, money, plTone, signedMoney, signedPct } from '../lib/format'

function Item({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex items-baseline gap-2 whitespace-nowrap border-r border-line px-4 first:pl-0">
      <span className="text-[11px] uppercase tracking-[0.06em] text-ink-muted">{label}</span>
      {children}
    </div>
  )
}

/** Account summary that stays visible on every page. Refreshes every minute. */
export function AccountStrip() {
  const account = useApi(() => api.account())
  const clock = useApi(() => api.clock())
  const health = useApi(() => api.health())

  const reloadAccount = account.reload
  const reloadClock = clock.reload
  const reloadHealth = health.reload
  useEffect(() => {
    const timer = setInterval(() => {
      reloadAccount()
      reloadClock()
      reloadHealth()
    }, 60_000)
    return () => clearInterval(timer)
  }, [reloadAccount, reloadClock, reloadHealth])

  const a = account.data
  const notConnected =
    account.error instanceof ApiError && account.error.code === 'broker_not_configured'
  const apiDown = health.error != null || (health.data && health.data.status !== 'ok')

  return (
    <div className="flex h-9 items-center overflow-x-auto border-b border-line bg-panel px-4 text-[12px]">
      {notConnected ? (
        <span className="text-ink-muted">Alpaca paper account not connected</span>
      ) : (
        <>
          <Item label="Equity">
            <span className="num text-ink">{money(a?.equity)}</span>
          </Item>
          <Item label="Day P&L">
            <span className={`num ${plTone(a?.day_pl)}`}>
              {signedMoney(a?.day_pl)}{' '}
              <span className="text-ink-muted">({signedPct(a?.day_pl_pct)})</span>
            </span>
          </Item>
          <Item label="Buying power">
            <span className="num text-ink">{money(a?.buying_power)}</span>
          </Item>
          <Item label="Cash">
            <span className="num text-ink">{money(a?.cash)}</span>
          </Item>
        </>
      )}
      {clock.data && (
        <Item label="Market">
          <span className={clock.data.is_open ? 'text-gain' : 'text-ink'}>
            {clock.data.is_open
              ? `Open · closes ${marketTime(clock.data.next_close)}`
              : `Closed · opens ${marketTime(clock.data.next_open, true)}`}
          </span>
        </Item>
      )}
      <div
        className="ml-auto flex items-center gap-1.5 whitespace-nowrap pl-4 text-ink-muted"
        role="status"
      >
        <span
          className={`h-1.5 w-1.5 ${apiDown ? 'bg-loss' : health.data ? 'bg-gain' : 'bg-ink-muted'}`}
          aria-hidden
        />
        {apiDown ? 'API offline' : health.data ? 'API online' : 'Checking API'}
      </div>
    </div>
  )
}
