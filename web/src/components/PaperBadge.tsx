/** Always-visible reminder that no real money is involved. */
export function PaperBadge() {
  return (
    <span
      className="inline-flex items-center gap-1.5 rounded-full border border-paper/40 bg-paper/10 px-2.5 py-0.5 text-xs font-semibold tracking-wide text-paper"
      title="Paper trading: simulated orders, no real money"
    >
      <span className="h-1.5 w-1.5 rounded-full bg-paper" aria-hidden />
      PAPER
    </span>
  )
}
