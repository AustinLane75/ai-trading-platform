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
        label: 'Short-term average',
        hint: 'Days in the shorter moving average (the medium-term trend). It must be above the long-term average, a sign of an uptrend.',
        min: 5,
        max: 200,
        step: 1,
        suffix: 'days',
        kind: 'number',
      },
      {
        key: 'sma_slow',
        label: 'Long-term average',
        hint: 'Days in the longer moving average (the long-term trend). The strategy only buys when the price is above it.',
        min: 20,
        max: 400,
        step: 1,
        suffix: 'days',
        kind: 'number',
      },
      {
        key: 'rsi_period',
        label: 'RSI period',
        hint: 'How many days RSI looks back. RSI is a 0 to 100 score of recent moves; low means the price just fell. Shorter periods react faster.',
        min: 2,
        max: 50,
        step: 1,
        suffix: 'days',
        kind: 'number',
      },
      {
        key: 'rsi_entry_max',
        label: 'Buy when RSI is below',
        hint: 'Buy only after a dip pushes RSI under this. Lower numbers wait for deeper dips.',
        min: 5,
        max: 60,
        step: 1,
        kind: 'number',
      },
      {
        key: 'require_macd_rising',
        label: 'Wait for momentum to turn up',
        hint: 'Only buy once momentum (MACD) starts improving, so you are less likely to buy while the price is still falling.',
        kind: 'toggle',
      },
      {
        key: 'min_down_days',
        label: 'Down days in a row',
        hint: 'Only buy if the dip included this many lower closes in a row within the last 10 days. 0 turns it off.',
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
        label: 'Sell when RSI is above',
        hint: 'Take profits once RSI rises above this, after a strong run up.',
        min: 50,
        max: 95,
        step: 1,
        kind: 'number',
      },
      {
        key: 'exit_below_sma_slow',
        label: 'Sell if the uptrend breaks',
        hint: 'Sell when the price closes under the long-term average.',
        kind: 'toggle',
      },
      {
        key: 'exit_below_sma_fast',
        label: 'Sell below short-term average',
        hint: 'Sell when the price closes under the short-term average. Off by default: a dip buy is usually already below it, so this would sell the next day.',
        kind: 'toggle',
      },
      {
        key: 'max_holding_days',
        label: 'Max days to hold',
        hint: 'Sell after this many trading days no matter what.',
        min: 1,
        max: 250,
        step: 1,
        suffix: 'days',
        kind: 'number',
      },
      {
        key: 'stop_atr_multiple',
        label: 'Stop-loss distance',
        hint: "How far below the buy price the automatic stop-loss sits, measured in ATR (a stock's typical daily move). 2 means two typical days of falling.",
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
        hint: 'Share counts are sized so that hitting the stop-loss loses about this much of the account.',
        min: 0.1,
        max: 2,
        step: 0.1,
        suffix: '% equity',
        kind: 'number',
      },
      {
        key: 'max_positions',
        label: 'Max positions',
        hint: 'The most different stocks this strategy holds at once.',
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
  if (config.sma_fast >= config.sma_slow)
    return 'Short-term average must be shorter than long-term average.'
  if (config.rsi_entry_max >= config.rsi_exit)
    return 'The buy RSI level must be lower than the sell RSI level.'
  return null
}
