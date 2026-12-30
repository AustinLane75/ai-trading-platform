import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { linkClass } from './Panel'
import { PaperBadge } from './PaperBadge'
import { ThemeSwitch } from './ThemeSwitch'

import { CONTACT_EMAIL as CONTACT, SITE_NAME } from '../lib/site'

const YEAR = new Date().getFullYear()

export function Logo() {
  return (
    <Link
      to="/"
      className="inline-flex items-center gap-2 text-[14px] font-semibold tracking-tight"
    >
      <img src="/favicon.svg" alt="" width={18} height={18} />
      AI Trading
    </Link>
  )
}

export function PublicHeader() {
  return (
    <header className="sticky top-0 z-10 border-b border-line bg-panel-2">
      <div className="mx-auto flex h-11 max-w-[1100px] items-center gap-3 px-4">
        <Logo />
        <span className="hidden sm:inline-flex">
          <PaperBadge />
        </span>
        <div className="ml-auto flex items-center gap-3">
          <ThemeSwitch />
          <Link className={linkClass} to="/login">
            Sign in
          </Link>
        </div>
      </div>
    </header>
  )
}

export function PublicFooter() {
  return (
    <footer className="border-t border-line">
      <div className="mx-auto max-w-[1100px] space-y-3 px-4 py-8 text-[12px] text-ink-muted">
        <nav aria-label="Footer" className="flex flex-wrap gap-x-5 gap-y-1">
          <Link className="hover:text-ink" to="/welcome">
            Home
          </Link>
          <Link className="hover:text-ink" to="/privacy">
            Privacy
          </Link>
          <Link className="hover:text-ink" to="/terms">
            Terms
          </Link>
          <Link className="hover:text-ink" to="/login">
            Sign in
          </Link>
          {CONTACT && (
            <a className="hover:text-ink" href={`mailto:${CONTACT}`}>
              {CONTACT}
            </a>
          )}
        </nav>
        <p>
          For education and practice only. Not investment advice. Trading involves risk, and past or
          simulated results don’t guarantee future returns. Market data from Alpaca.
        </p>
        <p>
          © {YEAR} {SITE_NAME}
        </p>
      </div>
    </footer>
  )
}

/** Header, centered content and footer for the public pages (privacy, terms, 404). */
export function PublicPage({ children }: { children: ReactNode }) {
  return (
    <div className="flex min-h-full flex-col bg-surface">
      <PublicHeader />
      <main className="mx-auto w-full max-w-[760px] flex-1 px-4 py-10">{children}</main>
      <PublicFooter />
    </div>
  )
}
