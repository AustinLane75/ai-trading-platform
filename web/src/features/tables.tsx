import type { Order, Position } from '../api/client'
import type { Column } from '../components/Table'
import { dateTime, money, num, plTone, signedMoney, signedPct } from '../lib/format'

export const positionColumns: Column<Position>[] = [
  { header: 'Symbol', cell: (p) => <span className="font-medium">{p.symbol}</span> },
  { header: 'Qty', cell: (p) => num(p.qty, 4), align: 'right' },
  { header: 'Avg entry', cell: (p) => money(p.avg_entry_price), align: 'right' },
  { header: 'Price', cell: (p) => money(p.current_price), align: 'right' },
  { header: 'Market value', cell: (p) => money(p.market_value), align: 'right' },
  {
    header: 'Today',
    cell: (p) => (
      <span className={plTone(p.unrealized_intraday_pl)}>
        {signedMoney(p.unrealized_intraday_pl)}
      </span>
    ),
    align: 'right',
  },
  {
    header: 'Unrealized P&L',
    cell: (p) => (
      <span className={plTone(p.unrealized_pl)}>
        {signedMoney(p.unrealized_pl)}{' '}
        <span className="text-xs">({signedPct(p.unrealized_pl_pct)})</span>
      </span>
    ),
    align: 'right',
  },
]

const statusTone: Record<string, string> = {
  filled: 'text-gain',
  canceled: 'text-ink-muted',
  expired: 'text-ink-muted',
  rejected: 'text-loss',
}

export const orderColumns: Column<Order>[] = [
  { header: 'Submitted', cell: (o) => dateTime(o.submitted_at ?? o.created_at) },
  { header: 'Symbol', cell: (o) => <span className="font-medium">{o.symbol}</span> },
  {
    header: 'Side',
    cell: (o) => (
      <span className={o.side === 'buy' ? 'text-gain' : 'text-loss'}>{o.side.toUpperCase()}</span>
    ),
  },
  { header: 'Type', cell: (o) => o.type },
  {
    header: 'Qty',
    cell: (o) => (o.qty != null ? num(o.qty, 4) : money(o.notional)),
    align: 'right',
  },
  { header: 'Filled', cell: (o) => num(o.filled_qty, 4), align: 'right' },
  { header: 'Avg fill', cell: (o) => money(o.filled_avg_price), align: 'right' },
  {
    header: 'Status',
    cell: (o) => (
      <span className={statusTone[o.status] ?? 'text-ink'}>{o.status.replaceAll('_', ' ')}</span>
    ),
  },
]
