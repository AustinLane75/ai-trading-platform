const TONES: Record<string, string> = {
  active: 'text-gain',
  open: 'text-gain',
  submitted: 'text-gain',
  paused: 'text-paper',
  pending: 'text-paper',
  opening: 'text-paper',
  closing: 'text-paper',
  rejected: 'text-loss',
  draft: 'text-ink-muted',
  skipped: 'text-ink-muted',
  expired: 'text-ink-muted',
  closed: 'text-ink-muted',
  retired: 'text-ink-muted',
}

/** A status word in its color, like a brokerage order blotter. */
export function StatusText({ status }: { status: string }) {
  return <span className={`capitalize ${TONES[status] ?? 'text-ink'}`}>{status}</span>
}
