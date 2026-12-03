import type { HealthStatus } from '../api/client'

/** Words and colors for each "is it still working?" status. */
export const HEALTH: Record<HealthStatus, { word: string; tone: string }> = {
  on_track: { word: 'On track', tone: 'text-gain' },
  watch: { word: 'Watch', tone: 'text-paper' },
  off_track: { word: 'Off track', tone: 'text-loss' },
  too_early: { word: 'Too early', tone: 'text-ink-muted' },
  no_baseline: { word: 'No backtest', tone: 'text-ink-muted' },
  not_running: { word: 'Not running', tone: 'text-ink-muted' },
}
