import { PageHeader, Panel } from '../components/Panel'
import type { NavItem } from './nav'

/** Stand-in for pages whose features arrive in later phases. */
export function PlaceholderPage({ item }: { item: NavItem }) {
  return (
    <div className="mx-auto max-w-[1400px]">
      <PageHeader title={item.title} subtitle={item.description} />
      <Panel>
        <p className="py-6 text-center text-ink-muted">
          Available in Phase {item.phase} of the roadmap.
        </p>
      </Panel>
    </div>
  )
}
