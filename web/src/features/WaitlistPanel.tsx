import { Download } from 'lucide-react'
import { api } from '../api/client'
import type { WaitlistSummary } from '../api/client'
import { ErrorState, Loading } from '../components/ErrorState'
import { Panel, buttonClass } from '../components/Panel'
import { Table } from '../components/Table'
import { useApi } from '../hooks/useApi'
import { INTEREST_LABEL, toCsv } from '../lib/waitlist'

function download(summary: WaitlistSummary) {
  const url = URL.createObjectURL(new Blob([toCsv(summary.signups)], { type: 'text/csv' }))
  const a = document.createElement('a')
  a.href = url
  a.download = 'waitlist.csv'
  a.click()
  URL.revokeObjectURL(url)
}

/** Only the site owner sees this: who joined the waitlist from the public front page. */
export function WaitlistPanel() {
  const access = useApi(() => api.waitlistAccess())
  if (!access.data?.owner) return null
  return <WaitlistBody />
}

function WaitlistBody() {
  const list = useApi(() => api.waitlist())
  const data = list.data
  return (
    <Panel
      title="Waitlist"
      description="People who signed up on the public front page. Only you can see this."
      action={
        data && data.total > 0 ? (
          <button
            type="button"
            className={`${buttonClass} inline-flex h-6 items-center gap-1.5`}
            onClick={() => download(data)}
          >
            <Download aria-hidden size={13} /> Download CSV
          </button>
        ) : null
      }
      flush
    >
      {list.error ? (
        <ErrorState error={list.error} onRetry={list.reload} />
      ) : !data ? (
        <Loading />
      ) : (
        <>
          <dl className="grid grid-cols-2 divide-x divide-line border-b border-line md:grid-cols-[1fr_1fr_3fr]">
            <div className="px-3 py-2">
              <dt className="text-ink-muted">Total signups</dt>
              <dd className="num text-[20px] font-semibold">{data.total}</dd>
            </div>
            <div className="px-3 py-2">
              <dt className="text-ink-muted">Last 7 days</dt>
              <dd className="num text-[20px] font-semibold">{data.last_7_days}</dd>
            </div>
            <div className="col-span-2 border-t border-line px-3 py-2 md:col-span-1 md:border-t-0">
              <dt className="text-ink-muted">What they want</dt>
              <dd className="mt-1 flex flex-wrap gap-x-4 gap-y-1">
                {Object.entries(data.by_interest)
                  .sort((a, b) => b[1] - a[1])
                  .map(([k, n]) => (
                    <span key={k}>
                      {INTEREST_LABEL[k] ?? k} <span className="num text-ink-muted">{n}</span>
                    </span>
                  ))}
              </dd>
            </div>
          </dl>
          <Table
            rows={data.signups}
            rowKey={(s) => s.email}
            empty="No signups yet. Share the front page to start collecting them."
            columns={[
              { header: 'Email', cell: (s) => s.email },
              { header: 'Interested in', cell: (s) => INTEREST_LABEL[s.interest ?? 'not_given'] },
              {
                header: 'Signed up',
                align: 'right',
                cell: (s) => new Date(s.created_at).toLocaleDateString(),
              },
            ]}
          />
        </>
      )}
    </Panel>
  )
}
