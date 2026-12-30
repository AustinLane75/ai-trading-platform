/** The main navigation, in order. */
export interface NavItem {
  path: string
  label: string
  title: string
  description: string
}

export const NAV_ITEMS: NavItem[] = [
  {
    path: '/',
    label: 'Dashboard',
    title: 'Dashboard',
    description: 'Balances, P&L, positions and recent orders.',
  },
  {
    path: '/strategy-builder',
    label: 'Strategy Builder',
    title: 'AI Strategy Builder',
    description: 'Describe a strategy in plain English and get a validated configuration.',
  },
  {
    path: '/scanner',
    label: 'Scanner',
    title: 'Market Scanner',
    description: 'Your watchlist with daily indicators.',
  },
  {
    path: '/strategies',
    label: 'Strategies',
    title: 'Strategies',
    description: 'Activate, pause and review every strategy and its decisions.',
  },
  {
    path: '/portfolio',
    label: 'Portfolio',
    title: 'Portfolio',
    description: 'Positions and unrealized P&L.',
  },
  {
    path: '/backtesting',
    label: 'Backtesting',
    title: 'Backtesting',
    description: 'Test strategies on history with costs, slippage and walk-forward splits.',
  },
  {
    path: '/history',
    label: 'History',
    title: 'Trade History',
    description: 'Every order in your paper account.',
  },
  {
    path: '/settings',
    label: 'Settings',
    title: 'Settings',
    description: 'Risk limits and the kill switch.',
  },
]
