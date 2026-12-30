/**
 * Where crashes are reported. For now they go to the browser console; once error
 * tracking (Sentry) is set up at launch, this is the one place that changes.
 */
export function reportCrash(error: unknown, componentStack?: string) {
  console.error('LaneX crashed:', error, componentStack ?? '')
}
