import type { NavItem } from './nav'

/** Stand-in for pages whose features arrive in later phases. */
export function PlaceholderPage({ item }: { item: NavItem }) {
  return (
    <section className="mx-auto max-w-5xl">
      <h1 className="text-xl font-semibold tracking-tight">{item.label}</h1>
      <p className="mt-1 text-sm text-ink-muted">{item.description}</p>
      <div className="mt-6 rounded-xl border border-dashed border-line bg-panel/50 p-10 text-center">
        <p className="text-sm text-ink-muted">Arrives in Phase {item.phase} of the roadmap.</p>
      </div>
    </section>
  )
}
