import type { ReactNode } from 'react'
import type { GlossaryKey } from '../lib/glossary'
import { Term } from './InfoTip'

/** A flat, bordered box with a small header bar. The basic building block of every page. */
export function Panel({
  title,
  info,
  description,
  action,
  children,
  className = '',
  flush = false,
}: {
  title?: string
  /** Glossary entry explaining the panel's subject. */
  info?: GlossaryKey
  /** One short sentence under the header saying what this box is for. */
  description?: ReactNode
  action?: ReactNode
  children: ReactNode
  className?: string
  /** Remove inner padding, for tables that run edge to edge. */
  flush?: boolean
}) {
  return (
    <section className={`border border-line bg-panel ${className}`}>
      {(title || action) && (
        <header className="flex h-8 items-center justify-between gap-4 border-b border-line bg-panel-2 px-3">
          {title && (
            <h2 className="text-[11px] font-semibold uppercase tracking-[0.08em] text-ink-muted">
              {info ? <Term k={info}>{title}</Term> : title}
            </h2>
          )}
          {action}
        </header>
      )}
      {description && (
        <p className="border-b border-line px-3 py-1.5 text-[12px] text-ink-muted">{description}</p>
      )}
      <div className={flush ? '' : 'p-3'}>{children}</div>
    </section>
  )
}

export function PageHeader({
  title,
  subtitle,
  action,
}: {
  title: string
  subtitle?: string
  action?: ReactNode
}) {
  return (
    <div className="mb-3 flex flex-wrap items-end justify-between gap-3 border-b border-line pb-2">
      <div className="flex items-baseline gap-3">
        <h1 className="text-[17px] font-semibold">{title}</h1>
        {subtitle && <p className="text-ink-muted">{subtitle}</p>}
      </div>
      {action}
    </div>
  )
}

/** Label/value rows, like a balances box on a statement. */
export function KeyValues({
  rows,
}: {
  rows: { label: string; value: ReactNode; tone?: string; hint?: string; info?: GlossaryKey }[]
}) {
  return (
    <dl className="divide-y divide-line">
      {rows.map((row) => (
        <div key={row.label} className="flex items-baseline justify-between gap-4 px-3 py-1.5">
          <dt className="text-ink-muted">
            {row.info ? <Term k={row.info}>{row.label}</Term> : row.label}
            {row.hint && <span className="block text-[11px]">{row.hint}</span>}
          </dt>
          <dd className={`num ${row.tone ?? 'text-ink'}`}>{row.value}</dd>
        </div>
      ))}
    </dl>
  )
}

export const linkClass = 'text-accent underline underline-offset-2 hover:no-underline'
export const buttonClass =
  'h-7 border border-line-strong bg-panel-2 px-3 text-ink hover:border-ink-muted disabled:opacity-50'
export const primaryButtonClass =
  'h-7 border border-accent bg-accent px-3 font-medium text-on-fill hover:brightness-110 disabled:opacity-50'
export const inputClass =
  'h-7 border border-line-strong bg-panel px-2 text-ink outline-none focus:border-accent'
