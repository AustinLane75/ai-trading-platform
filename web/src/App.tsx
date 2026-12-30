import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AuthProvider } from './auth/AuthContext'
import { AppLayout } from './layouts/AppLayout'
import { AuthPage } from './routes/AuthPage'
import { BacktestingPage } from './routes/BacktestingPage'
import { DashboardPage } from './routes/DashboardPage'
import { LandingPage } from './routes/LandingPage'
import { NAV_ITEMS } from './routes/nav'
import { PlaceholderPage } from './routes/PlaceholderPage'
import { PortfolioPage } from './routes/PortfolioPage'
import { RequireAuth } from './routes/RequireAuth'
import { ScannerPage } from './routes/ScannerPage'
import { SettingsPage } from './routes/SettingsPage'
import { StrategiesPage } from './routes/StrategiesPage'
import { StrategyBuilderPage } from './routes/StrategyBuilderPage'
import { TradeHistoryPage } from './routes/TradeHistoryPage'

// Pages that are built so far; the rest show a placeholder until their phase.
const PAGES: Record<string, () => React.JSX.Element> = {
  '/': DashboardPage,
  '/scanner': ScannerPage,
  '/portfolio': PortfolioPage,
  '/history': TradeHistoryPage,
  '/strategies': StrategiesPage,
  '/settings': SettingsPage,
  '/backtesting': BacktestingPage,
  '/strategy-builder': StrategyBuilderPage,
}

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/login" element={<AuthPage mode="login" />} />
      <Route path="/register" element={<AuthPage mode="register" />} />
      <Route path="/welcome" element={<LandingPage />} />
      <Route element={<RequireAuth />}>
        <Route element={<AppLayout />}>
          {NAV_ITEMS.map((item) => {
            const Page = PAGES[item.path]
            return (
              <Route
                key={item.path}
                path={item.path}
                element={Page ? <Page /> : <PlaceholderPage item={item} />}
              />
            )
          })}
        </Route>
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </BrowserRouter>
  )
}
