import { useState } from 'react'
import { api } from '../api/client'
import { ErrorState, Loading } from '../components/ErrorState'
import { PageHeader, Panel } from '../components/Panel'
import { Segmented } from '../components/Segmented'
import { Table } from '../components/Table'
import { orderColumns } from '../features/tables'
import { useApi } from '../hooks/useApi'

const FILTERS = ['all', 'open', 'closed'] as const
type Filter = (typeof FILTERS)[number]

export function TradeHistoryPage() {
  const [filter, setFilter] = useState<Filter>('all')
  const orders = useApi(() => api.orders(filter, 200), [filter])

  return (
    <div className="mx-auto max-w-[1400px] space-y-3">
      <PageHeader
        title="Trade History"
        subtitle="Orders in your Alpaca paper account, newest first"
      />
      {orders.error ? (
        <ErrorState error={orders.error} onRetry={orders.reload} />
      ) : (
        <Panel
          title="Orders"
          action={
            <Segmented label="Order status" options={FILTERS} value={filter} onChange={setFilter} />
          }
          flush
        >
          {orders.data ? (
            <Table
              columns={orderColumns}
              rows={orders.data}
              rowKey={(o) => o.id}
              empty="No orders match this filter."
            />
          ) : (
            <Loading />
          )}
        </Panel>
      )}
    </div>
  )
}
