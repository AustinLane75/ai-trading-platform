/** The main navigation, in order. `phase` is when the page gets real content. */
export interface NavItem {
  path: string
  label: string
  phase: number
  description: string
}

export const NAV_ITEMS: NavItem[] = [
  {
    path: '/',
    label: 'Dashboard',
    phase: 2,
    description: 'Equity, P&L, positions, recent trades and risk at a glance.',
  },
  {
    path: '/strategy-builder',
    label: 'AI Strategy Builder',
    phase: 5,
    description: 'Describe a strategy in plain English and get a validated configuration.',
  },
  {
    path: '/scanner',
    label: 'Market Scanner',
    phase: 3,
    description: 'Signals across your watchlist from active strategies.',
  },
  {
    path: '/strategies',
    label: 'Active Strategies',
    phase: 3,
    description: 'Activate, pause and review every strategy and its decisions.',
  },
  {
    path: '/portfolio',
    label: 'Portfolio',
    phase: 2,
    description: 'Positions, realized and unrealized P&L, per-strategy performance.',
  },
  {
    path: '/backtesting',
    label: 'Backtesting',
    phase: 4,
    description: 'Test strategies on history with costs, slippage and walk-forward splits.',
  },
  {
    path: '/history',
    label: 'Trade History',
    phase: 2,
    description: 'Every order and fill, with the decision that caused it.',
  },
  {
    path: '/settings',
    label: 'Settings',
    phase: 3,
    description: 'Risk limits, kill switch, watchlists and account.',
  },
]
