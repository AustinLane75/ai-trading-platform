import { api } from '../api/client'
import { ErrorState, Loading } from '../components/ErrorState'
import { PageHeader, Panel } from '../components/Panel'
import { Table } from '../components/Table'
import { positionColumns } from '../features/tables'
import { useApi } from '../hooks/useApi'
import { money, plTone, signedMoney } from '../lib/format'

function Figure({
  label,
  value,
  tone = 'text-ink',
}: {
  label: string
  value: string
  tone?: string
}) {
  return (
    <div className="border-r border-line px-4 py-2 last:border-r-0">
      <p className="text-[11px] uppercase tracking-[0.06em] text-ink-muted">{label}</p>
      <p className={`num mt-0.5 text-[15px] ${tone}`}>{value}</p>
    </div>
  )
}

export function PortfolioPage() {
  const account = useApi(() => api.account())
  const positions = useApi(() => api.positions())
  const error = account.error ?? positions.error

  const rows = positions.data ?? []
  const unrealized = rows.reduce((sum, p) => sum + p.unrealized_pl, 0)
  const today = rows.reduce((sum, p) => sum + p.unrealized_intraday_pl, 0)
  const invested = rows.reduce((sum, p) => sum + p.market_value, 0)

  return (
    <div className="mx-auto max-w-[1400px] space-y-3">
      <PageHeader title="Portfolio" subtitle="Positions in your Alpaca paper account" />
      {error ? (
        <ErrorState error={error} onRetry={() => (account.reload(), positions.reload())} />
      ) : (
        <>
          <div className="grid grid-cols-2 border border-line bg-panel md:grid-cols-4">
            <Figure label="Market value" value={positions.data ? money(invested) : '—'} />
            <Figure
              label="Today's gain"
              value={positions.data ? signedMoney(today) : '—'}
              tone={plTone(today)}
            />
            <Figure
              label="Unrealized gain"
              value={positions.data ? signedMoney(unrealized) : '—'}
              tone={plTone(unrealized)}
            />
            <Figure label="Cash" value={account.data ? money(account.data.cash) : '—'} />
          </div>
          <Panel title={`Positions${positions.data ? ` (${rows.length})` : ''}`} flush>
            {positions.data ? (
              <Table
                columns={positionColumns}
                rows={rows}
                rowKey={(p) => p.symbol}
                empty="No open positions. Strategies start trading in Phase 3."
              />
            ) : (
              <Loading />
            )}
          </Panel>
          <p className="text-[12px] text-ink-muted">
            Per-strategy performance and realized P&L arrive in Phase 3, when strategies place their
            own trades.
          </p>
        </>
      )}
    </div>
  )
}
