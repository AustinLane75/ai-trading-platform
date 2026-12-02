/** Always-visible reminder that no real money is involved. */
export function PaperBadge() {
  return (
    <span
      className="inline-flex h-5 items-center border border-paper/60 px-1.5 text-[10px] font-semibold uppercase tracking-[0.12em] text-paper"
      title="Paper trading: simulated orders, no real money"
    >
      Paper account
    </span>
  )
}
