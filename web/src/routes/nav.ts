/** The main navigation, in order. `phase` is when the page gets real content. */
export interface NavItem {
  path: string
  label: string
  title: string
  phase: number
  description: string
}

export const NAV_ITEMS: NavItem[] = [
  {
    path: '/',
    label: 'Dashboard',
    title: 'Dashboard',
    phase: 2,
    description: 'Balances, P&L, positions and recent orders.',
  },
  {
    path: '/strategy-builder',
    label: 'Strategy Builder',
    title: 'AI Strategy Builder',
    phase: 5,
    description: 'Describe a strategy in plain English and get a validated configuration.',
  },
  {
    path: '/scanner',
    label: 'Scanner',
    title: 'Market Scanner',
    phase: 2,
    description: 'Your watchlist with daily indicators.',
  },
  {
    path: '/strategies',
    label: 'Strategies',
    title: 'Active Strategies',
    phase: 3,
    description: 'Activate, pause and review every strategy and its decisions.',
  },
  {
    path: '/portfolio',
    label: 'Portfolio',
    title: 'Portfolio',
    phase: 2,
    description: 'Positions and unrealized P&L.',
  },
  {
    path: '/backtesting',
    label: 'Backtesting',
    title: 'Backtesting',
    phase: 4,
    description: 'Test strategies on history with costs, slippage and walk-forward splits.',
  },
  {
    path: '/history',
    label: 'History',
    title: 'Trade History',
    phase: 2,
    description: 'Every order in your paper account.',
  },
  {
    path: '/settings',
    label: 'Settings',
    title: 'Settings',
    phase: 3,
    description: 'Risk limits, kill switch, watchlists and account.',
  },
]
