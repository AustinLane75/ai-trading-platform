import type { ReactNode } from 'react'
import type { GlossaryKey } from '../lib/glossary'
import { Term } from './InfoTip'

export interface Column<T> {
  header: string
  /** Glossary entry explaining this column, shown as an (i) next to the header. */
  info?: GlossaryKey
  cell: (row: T) => ReactNode
  /** Right-aligned columns are numbers and use the monospace font. */
  align?: 'left' | 'right'
}

/** A dense data table: compact rows, hairline dividers, numbers aligned right. */
export function Table<T>({
  columns,
  rows,
  rowKey,
  empty,
  onRowClick,
  selectedKey,
}: {
  columns: Column<T>[]
  rows: T[]
  rowKey: (row: T) => string
  empty: string
  onRowClick?: (row: T) => void
  selectedKey?: string | null
}) {
  if (rows.length === 0) return <p className="px-3 py-6 text-center text-ink-muted">{empty}</p>
  return (
    <div className="overflow-x-auto">
      <table className="w-full border-collapse">
        <thead>
          <tr className="border-b border-line bg-panel-2">
            {columns.map((c) => (
              <th
                key={c.header}
                scope="col"
                className={`h-7 whitespace-nowrap px-3 text-[11px] font-medium uppercase tracking-[0.06em] text-ink-muted ${
                  c.align === 'right' ? 'text-right' : 'text-left'
                }`}
              >
                {c.info ? (
                  <Term k={c.info}>{c.header}</Term>
                ) : (
                  c.header || <span className="sr-only">Actions</span>
                )}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => {
            const key = rowKey(row)
            return (
              <tr
                key={key}
                onClick={onRowClick ? () => onRowClick(row) : undefined}
                aria-selected={selectedKey === key || undefined}
                className={`border-b border-line last:border-b-0 ${onRowClick ? 'cursor-pointer hover:bg-panel-2' : ''} ${
                  selectedKey === key ? 'bg-panel-2 shadow-[inset_2px_0_0_var(--accent)]' : ''
                }`}
              >
                {columns.map((c) => (
                  <td
                    key={c.header}
                    className={`h-7 whitespace-nowrap px-3 ${c.align === 'right' ? 'num text-right' : ''}`}
                  >
                    {c.cell(row)}
                  </td>
                ))}
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
