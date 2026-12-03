import type { Order, Position } from '../api/client'
import type { Column } from '../components/Table'
import { dateTime, money, num, plTone, signedMoney, signedPct } from '../lib/format'

export const positionColumns: Column<Position>[] = [
  { header: 'Symbol', cell: (p) => <span className="font-semibold">{p.symbol}</span> },
  { header: 'Shares', cell: (p) => num(p.qty, 4), align: 'right' },
  { header: 'Avg cost', info: 'avgCost', cell: (p) => money(p.avg_entry_price), align: 'right' },
  { header: 'Price', info: 'price', cell: (p) => money(p.current_price), align: 'right' },
  { header: 'Value', info: 'marketValue', cell: (p) => money(p.market_value), align: 'right' },
  {
    header: 'Today',
    info: 'dayGain',
    cell: (p) => (
      <span className={plTone(p.unrealized_intraday_pl)}>
        {signedMoney(p.unrealized_intraday_pl)}
      </span>
    ),
    align: 'right',
  },
  {
    header: 'Total gain',
    info: 'totalGain',
    cell: (p) => <span className={plTone(p.unrealized_pl)}>{signedMoney(p.unrealized_pl)}</span>,
    align: 'right',
  },
  {
    header: 'Total %',
    cell: (p) => <span className={plTone(p.unrealized_pl)}>{signedPct(p.unrealized_pl_pct)}</span>,
    align: 'right',
  },
]

const statusTone: Record<string, string> = {
  filled: 'text-ink',
  canceled: 'text-ink-muted',
  expired: 'text-ink-muted',
  rejected: 'text-loss',
}

export const orderColumns: Column<Order>[] = [
  {
    header: 'Time',
    cell: (o) => <span className="num">{dateTime(o.submitted_at ?? o.created_at)}</span>,
  },
  { header: 'Symbol', cell: (o) => <span className="font-semibold">{o.symbol}</span> },
  {
    header: 'Action',
    cell: (o) => (
      <span className={o.side === 'buy' ? 'text-gain' : 'text-loss'}>
        {o.side === 'buy' ? 'Buy' : 'Sell'}
      </span>
    ),
  },
  {
    header: 'Type',
    info: 'orderType',
    cell: (o) => <span className="capitalize">{o.type.replaceAll('_', ' ')}</span>,
  },
  {
    header: 'Shares',
    cell: (o) => (o.qty != null ? num(o.qty, 4) : money(o.notional)),
    align: 'right',
  },
  { header: 'Filled', info: 'filled', cell: (o) => num(o.filled_qty, 4), align: 'right' },
  {
    header: 'Fill price',
    info: 'fillPrice',
    cell: (o) => money(o.filled_avg_price),
    align: 'right',
  },
  {
    header: 'Status',
    cell: (o) => (
      <span className={`capitalize ${statusTone[o.status] ?? 'text-ink'}`}>
        {o.status.replaceAll('_', ' ')}
      </span>
    ),
  },
]
