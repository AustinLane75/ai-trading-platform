import { LogOut, UserRound } from 'lucide-react'
import { NavLink, Outlet } from 'react-router-dom'
import { useAuth } from '../auth/useAuth'
import { AccountStrip } from '../components/AccountStrip'
import { PaperBadge } from '../components/PaperBadge'
import { ThemeSwitch } from '../components/ThemeSwitch'
import { NAV_ITEMS } from '../routes/nav'

export function AppLayout() {
  const { user, logout } = useAuth()

  return (
    <div className="flex h-full flex-col">
      <header className="flex h-11 shrink-0 items-stretch border-b border-line bg-panel-2 px-4">
        <div className="flex items-center gap-3 pr-6">
          <span className="text-[14px] font-semibold tracking-tight">AI Trading</span>
          <PaperBadge />
        </div>
        <nav className="flex items-stretch overflow-x-auto" aria-label="Main">
          {NAV_ITEMS.map((item) => (
            <NavLink
              key={item.path}
              to={item.path}
              end={item.path === '/'}
              className={({ isActive }) =>
                `flex items-center whitespace-nowrap border-b-2 px-3 ${
                  isActive
                    ? 'border-accent font-medium text-ink'
                    : 'border-transparent text-ink-muted hover:text-ink'
                }`
              }
            >
              {item.label}
            </NavLink>
          ))}
        </nav>
        <div className="ml-auto flex items-center gap-4 whitespace-nowrap pl-4 text-[12px]">
          <ThemeSwitch />
          <span className="hidden items-center gap-1.5 text-ink-muted lg:inline-flex">
            <UserRound size={14} strokeWidth={1.75} aria-hidden />
            {user?.email}
          </span>
          <button
            type="button"
            onClick={() => void logout()}
            className="inline-flex items-center gap-1.5 text-ink-muted hover:text-ink"
          >
            <LogOut size={14} strokeWidth={1.75} aria-hidden />
            Sign out
          </button>
        </div>
      </header>
      <AccountStrip />
      <main className="flex-1 overflow-y-auto p-4">
        <Outlet />
      </main>
    </div>
  )
}
