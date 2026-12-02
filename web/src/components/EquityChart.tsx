import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import type { EquityHistory } from '../api/client'
import { money, moneyCompact, shortDate, signedMoney } from '../lib/format'
import { ChartTooltip } from './ChartTooltip'

const LINE = 'var(--series-1)'

export function EquityChart({ history }: { history: EquityHistory }) {
  if (history.points.length < 2) {
    return (
      <p className="py-16 text-center text-ink-muted">
        Not enough history yet. Check back after a trading day.
      </p>
    )
  }
  return (
    <div className="h-[260px]" role="img" aria-label="Account equity over time">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={history.points} margin={{ top: 8, right: 20, bottom: 0, left: 8 }}>
          <CartesianGrid stroke="var(--line)" vertical={false} />
          <XAxis
            dataKey="timestamp"
            tickFormatter={shortDate}
            tick={{ fill: 'var(--ink-muted)', fontSize: 11, fontFamily: 'IBM Plex Mono' }}
            axisLine={false}
            tickLine={false}
            minTickGap={40}
          />
          <YAxis
            domain={['auto', 'auto']}
            tickFormatter={moneyCompact}
            tick={{ fill: 'var(--ink-muted)', fontSize: 11, fontFamily: 'IBM Plex Mono' }}
            axisLine={false}
            tickLine={false}
            width={64}
          />
          <ReferenceLine
            y={history.base_value}
            stroke="var(--ink-muted)"
            strokeDasharray="3 4"
            strokeOpacity={0.6}
          />
          <Tooltip
            cursor={{ stroke: 'var(--ink-muted)', strokeWidth: 1 }}
            content={({ active, payload }) => {
              const point = active ? payload?.[0]?.payload : null
              if (!point) return null
              return (
                <ChartTooltip
                  title={new Date(point.timestamp).toLocaleString('en-US', { dateStyle: 'medium' })}
                  rows={[
                    { label: 'Equity', value: money(point.equity), color: LINE },
                    { label: 'P&L for period', value: signedMoney(point.profit_loss) },
                  ]}
                />
              )
            }}
          />
          <Line
            type="monotone"
            dataKey="equity"
            stroke={LINE}
            strokeWidth={2}
            dot={false}
            activeDot={{ r: 4, strokeWidth: 2, stroke: 'var(--panel)' }}
            isAnimationActive={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  )
}
