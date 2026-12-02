import type { ReactNode } from 'react'

export interface Column<T> {
  header: string
  cell: (row: T) => ReactNode
  align?: 'left' | 'right'
}

/** A plain data table with right-aligned numeric columns. */
export function Table<T>({
  columns,
  rows,
  rowKey,
  empty,
  onRowClick,
}: {
  columns: Column<T>[]
  rows: T[]
  rowKey: (row: T) => string
  empty: string
  onRowClick?: (row: T) => void
}) {
  if (rows.length === 0) return <p className="py-8 text-center text-sm text-ink-muted">{empty}</p>
  return (
    <div className="-mx-5 overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="text-xs uppercase tracking-wider text-ink-muted">
            {columns.map((c) => (
              <th
                key={c.header}
                scope="col"
                className={`px-5 pb-2 font-medium ${c.align === 'right' ? 'text-right' : 'text-left'}`}
              >
                {c.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr
              key={rowKey(row)}
              onClick={onRowClick ? () => onRowClick(row) : undefined}
              className={`border-t border-line ${onRowClick ? 'cursor-pointer hover:bg-panel-raised/60' : ''}`}
            >
              {columns.map((c) => (
                <td
                  key={c.header}
                  className={`whitespace-nowrap px-5 py-2.5 tabular-nums ${c.align === 'right' ? 'text-right' : ''}`}
                >
                  {c.cell(row)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
