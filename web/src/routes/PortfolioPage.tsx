import { api } from '../api/client'
import { ErrorState, Loading } from '../components/ErrorState'
import { PageHeader, Panel } from '../components/Panel'
import { StatCard } from '../components/StatCard'
import { Table } from '../components/Table'
import { positionColumns } from '../features/tables'
import { useApi } from '../hooks/useApi'
import { money, plTone, signedMoney } from '../lib/format'

export function PortfolioPage() {
  const account = useApi(() => api.account())
  const positions = useApi(() => api.positions())
  const error = account.error ?? positions.error

  const rows = positions.data ?? []
  const unrealized = rows.reduce((sum, p) => sum + p.unrealized_pl, 0)
  const invested = rows.reduce((sum, p) => sum + p.market_value, 0)

  return (
    <div className="mx-auto max-w-6xl">
      <PageHeader title="Portfolio" subtitle="Positions in your Alpaca paper account." />
      {error ? (
        <ErrorState error={error} onRetry={() => (account.reload(), positions.reload())} />
      ) : (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <StatCard
              label="Market value"
              value={positions.data ? money(invested) : '—'}
              detail={`${rows.length} positions`}
            />
            <StatCard
              label="Unrealized P&L"
              value={positions.data ? signedMoney(unrealized) : '—'}
              tone={plTone(unrealized)}
            />
            <StatCard
              label="Buying power"
              value={account.data ? money(account.data.buying_power) : '—'}
              detail={account.data ? `Cash ${money(account.data.cash)}` : undefined}
            />
          </div>
          <Panel className="mt-4" title="Positions">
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
          <p className="mt-3 text-xs text-ink-muted">
            Per-strategy performance and realized P&L arrive in Phase 3, when strategies place their
            own trades.
          </p>
        </>
      )}
    </div>
  )
}
