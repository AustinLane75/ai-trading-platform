import type { NewsArticle } from '../api/client'

const nyDay = (d: Date) => d.toLocaleDateString('en-US', { timeZone: 'America/New_York' })

const when = (iso: string) => {
  const d = new Date(iso)
  const sameDay = nyDay(d) === nyDay(new Date())
  return d.toLocaleString('en-US', {
    timeZone: 'America/New_York',
    ...(sameDay ? {} : { month: 'short', day: 'numeric' }),
    hour: 'numeric',
    minute: '2-digit',
  })
}

/** Headlines, newest first, like a wire-service ticker. Links open the publisher's page. */
export function NewsList({
  articles,
  empty = 'No headlines yet.',
}: {
  articles: NewsArticle[]
  empty?: string
}) {
  if (!articles.length) return <p className="px-3 py-6 text-center text-ink-muted">{empty}</p>
  return (
    <ul className="divide-y divide-line">
      {articles.map((n) => (
        <li key={n.id} className="px-3 py-2">
          <div className="flex items-baseline gap-2 text-[11px] text-ink-muted">
            <span className="num whitespace-nowrap">{when(n.published_at)} ET</span>
            <span className="font-semibold text-ink">{n.symbols.slice(0, 4).join(' ')}</span>
            {n.source && <span className="ml-auto capitalize">{n.source}</span>}
          </div>
          <a
            href={n.url}
            target="_blank"
            rel="noopener noreferrer"
            className="mt-0.5 block leading-snug text-ink hover:text-accent hover:underline"
          >
            {n.headline}
          </a>
        </li>
      ))}
    </ul>
  )
}
