import { NavLink, Outlet } from 'react-router-dom'
import { useAuth } from '../auth/useAuth'
import { ApiStatus } from '../components/ApiStatus'
import { Logo } from '../components/Logo'
import { PaperBadge } from '../components/PaperBadge'
import { NAV_ITEMS } from '../routes/nav'

export function AppLayout() {
  const { user, logout } = useAuth()

  return (
    <div className="flex h-full">
      <aside className="hidden w-60 shrink-0 flex-col border-r border-line bg-panel md:flex">
        <div className="px-5 py-5">
          <Logo />
        </div>
        <nav className="flex-1 space-y-0.5 px-3" aria-label="Main">
          {NAV_ITEMS.map((item) => (
            <NavLink
              key={item.path}
              to={item.path}
              end={item.path === '/'}
              className={({ isActive }) =>
                `block rounded-md px-3 py-2 text-sm transition-colors duration-150 ${
                  isActive
                    ? 'bg-panel-raised font-medium text-ink'
                    : 'text-ink-muted hover:bg-panel-raised/60 hover:text-ink'
                }`
              }
            >
              {item.label}
            </NavLink>
          ))}
        </nav>
        <div className="border-t border-line px-5 py-4">
          <ApiStatus />
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-14 items-center justify-between border-b border-line px-6">
          <div className="flex items-center gap-3">
            <div className="md:hidden">
              <Logo />
            </div>
            <PaperBadge />
          </div>
          <div className="flex items-center gap-4 text-sm">
            <span className="hidden text-ink-muted sm:inline">{user?.email}</span>
            <button
              type="button"
              onClick={() => void logout()}
              className="rounded-md border border-line px-3 py-1.5 text-ink-muted transition-colors hover:border-ink-muted hover:text-ink"
            >
              Sign out
            </button>
          </div>
        </header>
        <main className="flex-1 overflow-y-auto p-6">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
