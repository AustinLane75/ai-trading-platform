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
import type { Bar } from '../api/client'
import { money, num, shortDate } from '../lib/format'
import { ChartTooltip } from './ChartTooltip'

const SERIES = [
  { key: 'close', label: 'Close', color: 'var(--color-series-1)' },
  { key: 'sma_50', label: '50-day avg', color: 'var(--color-series-2)' },
  { key: 'sma_200', label: '200-day avg', color: 'var(--color-series-3)' },
] as const

const axis = { fill: 'var(--color-ink-muted)', fontSize: 11 }

/** Daily closes with the 50- and 200-day moving averages, and RSI underneath. */
export function PriceChart({ bars }: { bars: Bar[] }) {
  return (
    <div>
      <ul className="mb-3 flex flex-wrap gap-4 text-xs text-ink-muted" aria-label="Legend">
        {SERIES.map((s) => (
          <li key={s.key} className="flex items-center gap-1.5">
            <span className="h-0.5 w-4 rounded" style={{ background: s.color }} aria-hidden />
            {s.label}
          </li>
        ))}
      </ul>
      <div className="h-64" role="img" aria-label="Price with 50- and 200-day moving averages">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={bars} syncId="price" margin={{ top: 4, right: 8, bottom: 0, left: 8 }}>
            <CartesianGrid stroke="var(--color-line)" vertical={false} />
            <XAxis
              dataKey="ts"
              tickFormatter={shortDate}
              tick={axis}
              axisLine={false}
              tickLine={false}
              minTickGap={48}
            />
            <YAxis
              domain={['auto', 'auto']}
              tick={axis}
              axisLine={false}
              tickLine={false}
              width={56}
            />
            <Tooltip
              cursor={{ stroke: 'var(--color-ink-muted)', strokeWidth: 1 }}
              content={({ active, payload }) => {
                const bar = active ? (payload?.[0]?.payload as Bar | undefined) : undefined
                if (!bar) return null
                return (
                  <ChartTooltip
                    title={new Date(bar.ts).toLocaleDateString('en-US', { dateStyle: 'medium' })}
                    rows={[
                      ...SERIES.map((s) => ({
                        label: s.label,
                        value: money(bar[s.key]),
                        color: s.color,
                      })),
                      { label: 'RSI 14', value: num(bar.rsi_14, 1) },
                    ]}
                  />
                )
              }}
            />
            {SERIES.map((s) => (
              <Line
                key={s.key}
                type="monotone"
                dataKey={s.key}
                stroke={s.color}
                strokeWidth={2}
                dot={false}
                connectNulls
                isAnimationActive={false}
              />
            ))}
          </LineChart>
        </ResponsiveContainer>
      </div>
      <p className="mt-4 text-xs text-ink-muted">
        RSI (14): above 70 often reads as overbought, below 30 as oversold
      </p>
      <div className="h-24" role="img" aria-label="Relative strength index">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={bars} syncId="price" margin={{ top: 4, right: 8, bottom: 0, left: 8 }}>
            <XAxis dataKey="ts" hide />
            <YAxis
              domain={[0, 100]}
              ticks={[30, 70]}
              tick={axis}
              axisLine={false}
              tickLine={false}
              width={56}
            />
            <ReferenceLine y={70} stroke="var(--color-line)" />
            <ReferenceLine y={30} stroke="var(--color-line)" />
            <Tooltip
              content={() => null}
              cursor={{ stroke: 'var(--color-ink-muted)', strokeWidth: 1 }}
            />
            <Line
              type="monotone"
              dataKey="rsi_14"
              stroke="var(--color-series-1)"
              strokeWidth={1.5}
              dot={false}
              isAnimationActive={false}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  )
}
