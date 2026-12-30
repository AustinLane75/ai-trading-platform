import { CircleHelp, LogOut, Menu, UserRound, X } from 'lucide-react'
import { useState } from 'react'
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom'
import { useAuth } from '../auth/useAuth'
import { AccountStrip } from '../components/AccountStrip'
import { Logo } from '../components/Brand'
import { PaperBadge } from '../components/PaperBadge'
import { ThemeSwitch } from '../components/ThemeSwitch'
import { useTitle } from '../lib/useTitle'
import { NAV_ITEMS } from '../routes/nav'

function navClass(isActive: boolean, vertical: boolean) {
  if (vertical)
    return `block border-l-2 px-4 py-2.5 text-[14px] ${
      isActive ? 'border-accent bg-panel font-medium text-ink' : 'border-transparent text-ink-muted'
    }`
  return `flex items-center whitespace-nowrap border-b-2 px-3 ${
    isActive
      ? 'border-accent font-medium text-ink'
      : 'border-transparent text-ink-muted hover:text-ink'
  }`
}

export function AppLayout() {
  const { user, logout } = useAuth()
  const { pathname } = useLocation()
  const [menuFor, setMenuFor] = useState<string | null>(null)
  // The phone menu closes by itself when the page changes.
  const menuOpen = menuFor === pathname
  const current = NAV_ITEMS.find((item) => item.path === pathname)
  useTitle(current?.title ?? null)

  return (
    <div className="flex h-full flex-col">
      <header className="flex h-11 shrink-0 items-stretch border-b border-line bg-panel-2 px-3 sm:px-4">
        <div className="flex items-center gap-3 pr-4 xl:pr-6">
          <Logo />
          <PaperBadge />
        </div>
        <nav className="hidden items-stretch overflow-x-auto lg:flex" aria-label="Main">
          {NAV_ITEMS.map((item) => (
            <NavLink
              key={item.path}
              to={item.path}
              end={item.path === '/'}
              className={({ isActive }) => navClass(isActive, false)}
            >
              {item.label}
            </NavLink>
          ))}
        </nav>
        <div className="ml-auto flex items-center gap-4 whitespace-nowrap pl-3 text-[12px]">
          <span className="hidden sm:inline-flex">
            <ThemeSwitch />
          </span>
          <span className="hidden items-center gap-1.5 text-ink-muted 2xl:inline-flex">
            <UserRound size={14} strokeWidth={1.75} aria-hidden />
            {user?.email}
          </span>
          <Link
            to="/help"
            className="hidden items-center gap-1.5 text-ink-muted hover:text-ink lg:inline-flex"
          >
            <CircleHelp size={14} strokeWidth={1.75} aria-hidden />
            Help
          </Link>
          <button
            type="button"
            onClick={() => void logout()}
            className="hidden items-center gap-1.5 text-ink-muted hover:text-ink lg:inline-flex"
          >
            <LogOut size={14} strokeWidth={1.75} aria-hidden />
            Sign out
          </button>
          <button
            type="button"
            className="grid h-8 w-8 place-items-center border border-line-strong lg:hidden"
            aria-label={menuOpen ? 'Close menu' : 'Open menu'}
            aria-expanded={menuOpen}
            aria-controls="phone-menu"
            onClick={() => setMenuFor(menuOpen ? null : pathname)}
          >
            {menuOpen ? <X size={16} aria-hidden /> : <Menu size={16} aria-hidden />}
          </button>
        </div>
      </header>
      {menuOpen && (
        <div id="phone-menu" className="border-b border-line bg-panel-2 lg:hidden">
          <nav aria-label="Menu" className="py-1">
            {NAV_ITEMS.map((item) => (
              <NavLink
                key={item.path}
                to={item.path}
                end={item.path === '/'}
                className={({ isActive }) => navClass(isActive, true)}
              >
                {item.label}
              </NavLink>
            ))}
          </nav>
          <div className="flex items-center justify-between gap-3 border-t border-line px-4 py-3 text-[12px]">
            <span className="min-w-0 truncate text-ink-muted">{user?.email}</span>
            <div className="flex shrink-0 items-center gap-3 whitespace-nowrap">
              <ThemeSwitch />
              <Link to="/help" className="text-ink-muted hover:text-ink">
                Help
              </Link>
              <button
                type="button"
                onClick={() => void logout()}
                className="inline-flex items-center gap-1.5 text-ink-muted hover:text-ink"
              >
                <LogOut size={14} strokeWidth={1.75} aria-hidden />
                Sign out
              </button>
            </div>
          </div>
        </div>
      )}
      <AccountStrip />
      <main className="flex-1 overflow-y-auto p-3 sm:p-4">
        <Outlet />
      </main>
    </div>
  )
}
