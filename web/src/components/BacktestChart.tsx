import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import type { Backtest } from '../api/client'
import { money, moneyCompact, tradingDay } from '../lib/format'
import { ChartTooltip } from './ChartTooltip'

const STRATEGY = 'var(--series-1)'
const BENCHMARK = 'var(--series-2)'
const tick = { fill: 'var(--ink-muted)', fontSize: 11, fontFamily: 'IBM Plex Mono' }
const year = (day: string) => day.slice(0, 4)

/** Account value over the whole test, the strategy against buying and holding SPY. */
export function BacktestChart({ backtest }: { backtest: Backtest }) {
  const { equity, benchmark_symbol: symbol } = backtest.results
  // One tick per year, on the first trading day of that year.
  const yearTicks = equity
    .filter((p, i) => i === 0 || year(p.date) !== year(equity[i - 1].date))
    .map((p) => p.date)
  return (
    <div className="h-[280px]" role="img" aria-label={`Strategy equity versus ${symbol}`}>
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={equity} margin={{ top: 8, right: 20, bottom: 0, left: 8 }}>
          <CartesianGrid stroke="var(--line)" vertical={false} />
          <XAxis
            dataKey="date"
            ticks={yearTicks}
            tickFormatter={year}
            tick={tick}
            axisLine={false}
            tickLine={false}
            interval="preserveStartEnd"
            minTickGap={24}
          />
          <YAxis
            domain={['auto', 'auto']}
            tickFormatter={moneyCompact}
            tick={tick}
            axisLine={false}
            tickLine={false}
            width={64}
          />
          <Legend
            verticalAlign="top"
            align="right"
            height={24}
            iconType="plainline"
            wrapperStyle={{ fontSize: 12, color: 'var(--ink-muted)' }}
          />
          <Tooltip
            cursor={{ stroke: 'var(--ink-muted)', strokeWidth: 1 }}
            content={({ active, payload }) => {
              const point = active ? payload?.[0]?.payload : null
              if (!point) return null
              return (
                <ChartTooltip
                  title={tradingDay(point.date)}
                  rows={[
                    { label: 'Strategy', value: money(point.strategy), color: STRATEGY },
                    {
                      label: `${symbol} buy and hold`,
                      value: money(point.benchmark),
                      color: BENCHMARK,
                    },
                  ]}
                />
              )
            }}
          />
          <Line
            name="Strategy"
            type="monotone"
            dataKey="strategy"
            stroke={STRATEGY}
            strokeWidth={2}
            dot={false}
            isAnimationActive={false}
          />
          <Line
            name={`${symbol} buy and hold`}
            type="monotone"
            dataKey="benchmark"
            stroke={BENCHMARK}
            strokeWidth={1.5}
            dot={false}
            isAnimationActive={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  )
}
