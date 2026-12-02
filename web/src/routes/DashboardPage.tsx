import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api/client'
import type { Period } from '../api/client'
import { EquityChart } from '../components/EquityChart'
import { ErrorState, Loading } from '../components/ErrorState'
import { PageHeader, Panel } from '../components/Panel'
import { Segmented } from '../components/Segmented'
import { StatCard } from '../components/StatCard'
import { Table } from '../components/Table'
import { orderColumns, positionColumns } from '../features/tables'
import { useApi } from '../hooks/useApi'
import { money, plTone, signedMoney, signedPct } from '../lib/format'

const PERIODS = ['1W', '1M', '3M', '6M', '1A'] as const

export function DashboardPage() {
  const [period, setPeriod] = useState<Period>('1M')
  const account = useApi(() => api.account())
  const history = useApi(() => api.equityHistory(period), [period])
  // A year of history gives the "overall" P&L since the account's first value.
  const overall = useApi(() => api.equityHistory('1A'))
  const positions = useApi(() => api.positions())
  const orders = useApi(() => api.orders('all', 5))
  const clock = useApi(() => api.clock())

  if (account.error) {
    return (
      <>
        <PageHeader title="Dashboard" />
        <ErrorState error={account.error} onRetry={account.reload} />
      </>
    )
  }

  const a = account.data
  const base = overall.data?.base_value
  const overallPl = a && base ? a.equity - base : null

  return (
    <div className="mx-auto max-w-6xl">
      <PageHeader
        title="Dashboard"
        subtitle={
          clock.data
            ? clock.data.is_open
              ? `Market open · closes ${new Date(clock.data.next_close).toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit' })}`
              : `Market closed · opens ${new Date(clock.data.next_open).toLocaleString('en-US', { weekday: 'short', hour: 'numeric', minute: '2-digit' })}`
            : undefined
        }
      />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="Equity"
          value={a ? money(a.equity) : '—'}
          detail={a ? `Cash ${money(a.cash)}` : undefined}
        />
        <StatCard
          label="Today"
          value={a ? signedMoney(a.day_pl) : '—'}
          detail={a ? signedPct(a.day_pl_pct) : undefined}
          tone={plTone(a?.day_pl)}
        />
        <StatCard
          label="Overall P&L"
          value={signedMoney(overallPl)}
          detail={
            base && overallPl != null
              ? `${signedPct(overallPl / base)} since ${money(base)}`
              : undefined
          }
          tone={plTone(overallPl)}
        />
        <StatCard
          label="Invested"
          value={a ? money(a.long_market_value) : '—'}
          detail={
            a && a.equity
              ? `${((a.long_market_value / a.equity) * 100).toFixed(1)}% of equity`
              : undefined
          }
        />
      </div>

      <Panel
        className="mt-4"
        title="Equity"
        action={
          <Segmented label="Chart period" options={PERIODS} value={period} onChange={setPeriod} />
        }
      >
        {history.error ? (
          <ErrorState error={history.error} onRetry={history.reload} />
        ) : history.data ? (
          <EquityChart history={history.data} />
        ) : (
          <Loading />
        )}
      </Panel>

      <div className="mt-4 grid grid-cols-1 gap-4 xl:grid-cols-2">
        <Panel
          title="Open positions"
          action={
            <Link to="/portfolio" className="text-xs text-accent hover:underline">
              View all
            </Link>
          }
        >
          {positions.data ? (
            <Table
              columns={positionColumns.filter((c) =>
                ['Symbol', 'Market value', 'Unrealized P&L'].includes(c.header),
              )}
              rows={positions.data}
              rowKey={(p) => p.symbol}
              empty="No open positions. Strategies start trading in Phase 3."
            />
          ) : positions.error ? (
            <ErrorState error={positions.error} />
          ) : (
            <Loading />
          )}
        </Panel>
        <Panel
          title="Recent orders"
          action={
            <Link to="/history" className="text-xs text-accent hover:underline">
              View all
            </Link>
          }
        >
          {orders.data ? (
            <Table
              columns={orderColumns.filter((c) =>
                ['Submitted', 'Symbol', 'Side', 'Status'].includes(c.header),
              )}
              rows={orders.data}
              rowKey={(o) => o.id}
              empty="No orders yet."
            />
          ) : orders.error ? (
            <ErrorState error={orders.error} />
          ) : (
            <Loading />
          )}
        </Panel>
      </div>
    </div>
  )
}
