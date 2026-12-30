import { lazy, Suspense } from 'react'
import type { ComponentType } from 'react'
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { AuthProvider } from './auth/AuthContext'
import { CrashScreen } from './components/CrashScreen'
import { PageLoading } from './components/PageLoading'
import { AppLayout } from './layouts/AppLayout'
import { AuthPage } from './routes/AuthPage'
import { HelpPage } from './routes/HelpPage'
import { LandingPage } from './routes/LandingPage'
import { PrivacyPage, TermsPage } from './routes/LegalPages'
import { NotFoundPage } from './routes/NotFoundPage'
import { NAV_ITEMS } from './routes/nav'
import { RequireAuth } from './routes/RequireAuth'

// The signed-in pages load on demand, so the landing and sign-in pages stay small.
// Each one (and the chart library the bigger ones use) arrives the first time it's opened.
const page = <K extends string>(load: () => Promise<Record<K, ComponentType>>, name: K) =>
  lazy(() => load().then((m) => ({ default: m[name] })))

const PAGES: Record<string, ComponentType> = {
  '/': page(() => import('./routes/DashboardPage'), 'DashboardPage'),
  '/scanner': page(() => import('./routes/ScannerPage'), 'ScannerPage'),
  '/portfolio': page(() => import('./routes/PortfolioPage'), 'PortfolioPage'),
  '/history': page(() => import('./routes/TradeHistoryPage'), 'TradeHistoryPage'),
  '/strategies': page(() => import('./routes/StrategiesPage'), 'StrategiesPage'),
  '/settings': page(() => import('./routes/SettingsPage'), 'SettingsPage'),
  '/backtesting': page(() => import('./routes/BacktestingPage'), 'BacktestingPage'),
  '/strategy-builder': page(() => import('./routes/StrategyBuilderPage'), 'StrategyBuilderPage'),
}

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/login" element={<AuthPage mode="login" />} />
      <Route path="/register" element={<AuthPage mode="register" />} />
      <Route path="/welcome" element={<LandingPage />} />
      <Route path="/privacy" element={<PrivacyPage />} />
      <Route path="/terms" element={<TermsPage />} />
      <Route path="/help" element={<HelpPage />} />
      <Route element={<RequireAuth />}>
        <Route element={<AppLayout />}>
          {NAV_ITEMS.map((item) => {
            const Page = PAGES[item.path]
            return (
              <Route
                key={item.path}
                path={item.path}
                element={
                  <Suspense fallback={<PageLoading />}>
                    <Page />
                  </Suspense>
                }
              />
            )
          })}
        </Route>
      </Route>
      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <CrashScreen>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </CrashScreen>
    </BrowserRouter>
  )
}
