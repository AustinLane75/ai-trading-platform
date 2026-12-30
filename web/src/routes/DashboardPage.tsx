import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api/client'
import type { Period } from '../api/client'
import { EquityChart } from '../components/EquityChart'
import { ErrorState, Loading } from '../components/ErrorState'
import { KeyValues, PageHeader, Panel, linkClass } from '../components/Panel'
import { Segmented } from '../components/Segmented'
import { Table } from '../components/Table'
import { BriefingPanel } from '../features/BriefingPanel'
import { CoachPanel } from '../features/CoachPanel'
import { GettingStarted } from '../features/GettingStarted'
import { HeadlinesPanel } from '../features/HeadlinesPanel'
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
  const orders = useApi(() => api.orders('all', 8))

  if (account.error) {
    return (
      <div className="mx-auto max-w-[1400px]">
        <PageHeader title="Dashboard" />
        <div className="mb-3">
          <GettingStarted />
        </div>
        <ErrorState error={account.error} onRetry={account.reload} />
      </div>
    )
  }

  const a = account.data
  const base = overall.data?.base_value
  const overallPl = a && base ? a.equity - base : null

  return (
    <div className="mx-auto max-w-[1400px] space-y-3">
      <PageHeader title="Dashboard" subtitle="How your paper account is doing, at a glance." />
      <GettingStarted />

      <div className="grid grid-cols-1 gap-3 lg:grid-cols-3">
        <Panel
          className="lg:col-span-2"
          title="Account value"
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
        <Panel title="Balances" flush>
          <KeyValues
            rows={[
              { label: 'Account value', info: 'accountValue', value: money(a?.equity) },
              {
                label: "Today's gain/loss",
                info: 'todayPl',
                value: a ? `${signedMoney(a.day_pl)} (${signedPct(a.day_pl_pct)})` : '—',
                tone: plTone(a?.day_pl),
              },
              {
                label: 'Total gain/loss',
                info: 'totalPl',
                value:
                  overallPl != null && base
                    ? `${signedMoney(overallPl)} (${signedPct(overallPl / base)})`
                    : '—',
                tone: plTone(overallPl),
                hint: base ? `Since starting at ${money(base)}` : undefined,
              },
              { label: 'Cash', info: 'cash', value: money(a?.cash) },
              { label: 'Buying power', info: 'buyingPower', value: money(a?.buying_power) },
              { label: 'Invested in stocks', info: 'invested', value: money(a?.long_market_value) },
              {
                label: '% invested',
                info: 'investedPct',
                value:
                  a && a.equity ? `${((a.long_market_value / a.equity) * 100).toFixed(1)}%` : '—',
              },
            ]}
          />
        </Panel>
      </div>

      <div className="grid grid-cols-1 gap-3 lg:grid-cols-3">
        <BriefingPanel className="lg:col-span-2" />
        <HeadlinesPanel />
      </div>

      <CoachPanel />

      <Panel
        title={`Positions${positions.data ? ` (${positions.data.length})` : ''}`}
        action={
          <Link to="/portfolio" className={`${linkClass} text-[12px]`}>
            Portfolio
          </Link>
        }
        flush
      >
        {positions.data ? (
          <Table
            columns={positionColumns}
            rows={positions.data}
            rowKey={(p) => p.symbol}
            empty="No open positions."
          />
        ) : positions.error ? (
          <div className="p-3">
            <ErrorState error={positions.error} />
          </div>
        ) : (
          <Loading />
        )}
      </Panel>

      <Panel
        title="Recent orders"
        action={
          <Link to="/history" className={`${linkClass} text-[12px]`}>
            Trade history
          </Link>
        }
        flush
      >
        {orders.data ? (
          <Table
            columns={orderColumns}
            rows={orders.data}
            rowKey={(o) => o.id}
            empty="No orders yet."
          />
        ) : orders.error ? (
          <div className="p-3">
            <ErrorState error={orders.error} />
          </div>
        ) : (
          <Loading />
        )}
      </Panel>
    </div>
  )
}
