import type { StrategyConfig } from '../api/client'

/** What the coach hands to the Backtesting page: changed rules, or a saved strategy. */
export interface BacktestPreset {
  name?: string
  config?: StrategyConfig
  strategyId?: string
}
