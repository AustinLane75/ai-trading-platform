import type { StrategyConfig } from '../api/client'

export interface NumberField {
  key: keyof StrategyConfig
  label: string
  hint: string
  min: number
  max: number
  step: number
  suffix?: string
  kind: 'number'
}

export interface ToggleField {
  key: keyof StrategyConfig
  label: string
  hint: string
  kind: 'toggle'
}

export type Field = NumberField | ToggleField

/** The Trend Pullback settings, grouped the way a trader thinks about them.
 *  Limits mirror the backend's validation so the form can't send bad values. */
export const FIELD_GROUPS: { title: string; fields: Field[] }[] = [
  {
    title: 'Entry',
    fields: [
      {
        key: 'sma_fast',
        label: 'Fast average',
        hint: 'Days in the shorter moving average',
        min: 5,
        max: 200,
        step: 1,
        suffix: 'days',
        kind: 'number',
      },
      {
        key: 'sma_slow',
        label: 'Slow average',
        hint: 'Days in the longer moving average. Price and the fast average must be above it.',
        min: 20,
        max: 400,
        step: 1,
        suffix: 'days',
        kind: 'number',
      },
      {
        key: 'rsi_period',
        label: 'RSI period',
        hint: 'Days used to compute RSI',
        min: 2,
        max: 50,
        step: 1,
        suffix: 'days',
        kind: 'number',
      },
      {
        key: 'rsi_entry_max',
        label: 'Buy below RSI',
        hint: 'Buy only after a pullback pushes RSI under this',
        min: 5,
        max: 60,
        step: 1,
        kind: 'number',
      },
      {
        key: 'require_macd_rising',
        label: 'MACD turning up',
        hint: 'Require the MACD histogram to rise on the signal day',
        kind: 'toggle',
      },
      {
        key: 'min_down_days',
        label: 'Down days in a row',
        hint: 'Require a run of this many lower closes in a row within the last 10 days. 0 turns it off.',
        min: 0,
        max: 10,
        step: 1,
        suffix: 'days',
        kind: 'number',
      },
    ],
  },
  {
    title: 'Exit',
    fields: [
      {
        key: 'rsi_exit',
        label: 'Sell above RSI',
        hint: 'Take profits once RSI rises above this',
        min: 50,
        max: 95,
        step: 1,
        kind: 'number',
      },
      {
        key: 'exit_below_sma_slow',
        label: 'Sell if uptrend breaks',
        hint: 'Sell when the close drops under the slow average',
        kind: 'toggle',
      },
      {
        key: 'exit_below_sma_fast',
        label: 'Sell below fast average',
        hint: 'Sell when the close drops under the fast average. Off by default: a pullback buy is usually already below it, so this sells the next day.',
        kind: 'toggle',
      },
      {
        key: 'max_holding_days',
        label: 'Max holding period',
        hint: 'Sell after this many trading days regardless',
        min: 1,
        max: 250,
        step: 1,
        suffix: 'days',
        kind: 'number',
      },
      {
        key: 'stop_atr_multiple',
        label: 'Stop-loss distance',
        hint: 'Stop = entry price minus this many ATR(14). Placed at Alpaca as a GTC stop order.',
        min: 0.5,
        max: 10,
        step: 0.5,
        suffix: '× ATR',
        kind: 'number',
      },
    ],
  },
  {
    title: 'Sizing',
    fields: [
      {
        key: 'risk_per_trade_pct',
        label: 'Risk per trade',
        hint: 'Shares are sized so hitting the stop loses about this much of equity',
        min: 0.1,
        max: 2,
        step: 0.1,
        suffix: '% equity',
        kind: 'number',
      },
      {
        key: 'max_positions',
        label: 'Max positions',
        hint: 'Most symbols this strategy holds at once',
        min: 1,
        max: 20,
        step: 1,
        kind: 'number',
      },
    ],
  },
]

export function validate(config: StrategyConfig): string | null {
  for (const group of FIELD_GROUPS) {
    for (const f of group.fields) {
      if (f.kind !== 'number') continue
      const value = config[f.key] as number
      if (!Number.isFinite(value) || value < f.min || value > f.max) {
        return `${f.label} must be between ${f.min} and ${f.max}.`
      }
    }
  }
  if (config.sma_fast >= config.sma_slow) return 'Fast average must be shorter than slow average.'
  if (config.rsi_entry_max >= config.rsi_exit) return 'Buy-below RSI must be under sell-above RSI.'
  return null
}
