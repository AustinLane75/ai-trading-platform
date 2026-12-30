import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { tokens } from '../api/client'
import { AppRoutes } from '../App'
import { AuthProvider } from '../auth/AuthContext'
import { GettingStarted } from '../features/GettingStarted'
import { healthOk, mockApi, pair, user } from '../test/mockApi'

afterEach(() => {
  vi.unstubAllGlobals()
  tokens.clear()
  localStorage.clear()
})

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </MemoryRouter>,
  )
}

const signedIn = (extra: Record<string, [number, unknown]> = {}) =>
  mockApi({
    'POST /auth/refresh': [200, pair],
    'GET /me': [200, user],
    'GET /health': [200, healthOk],
    ...extra,
  })

describe('public pages', () => {
  it('shows a 404 page for unknown links instead of silently redirecting', async () => {
    mockApi({})
    renderAt('/no-such-page')
    expect(
      await screen.findByRole('heading', { name: 'This page doesn’t exist' }),
    ).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Go to the home page' })).toHaveAttribute('href', '/')
    expect(document.title).toBe('Page not found · AI Trading')
  })

  it('has privacy and terms pages linked from the footer', async () => {
    mockApi({})
    renderAt('/privacy')
    expect(await screen.findByRole('heading', { name: 'Privacy policy' })).toBeInTheDocument()
    expect(screen.getByText(/don’t sell or rent your information/)).toBeInTheDocument()
    const footer = screen.getByRole('navigation', { name: 'Footer' })
    expect(within(footer).getByRole('link', { name: 'Terms' })).toHaveAttribute('href', '/terms')
    expect(screen.getByText(`© ${new Date().getFullYear()} AI Trading`)).toBeInTheDocument()

    await userEvent.setup().click(within(footer).getByRole('link', { name: 'Terms' }))
    expect(await screen.findByRole('heading', { name: 'Terms of use' })).toBeInTheDocument()
    expect(screen.getByText(/not a broker, investment adviser/)).toBeInTheDocument()
  })

  it('names each page in the browser tab', async () => {
    mockApi({})
    renderAt('/login')
    await screen.findByRole('heading', { name: 'Sign in' })
    expect(document.title).toBe('Sign in · AI Trading')
  })
})

describe('app shell', () => {
  it('titles signed-in pages and opens a phone menu that closes on navigation', async () => {
    signedIn()
    renderAt('/portfolio')
    await screen.findByRole('heading', { name: 'Portfolio' })
    expect(document.title).toBe('Portfolio · AI Trading')

    const u = userEvent.setup()
    await u.click(screen.getByRole('button', { name: 'Open menu' }))
    const menu = screen.getByRole('navigation', { name: 'Menu' })
    await u.click(within(menu).getByRole('link', { name: 'Settings' }))
    expect(await screen.findByRole('heading', { name: 'Settings' })).toBeInTheDocument()
    expect(screen.queryByRole('navigation', { name: 'Menu' })).not.toBeInTheDocument()
    expect(document.title).toBe('Settings · AI Trading')
  })

  it('makes the logo a link home', async () => {
    signedIn()
    renderAt('/portfolio')
    await screen.findByRole('heading', { name: 'Portfolio' })
    expect(screen.getByRole('link', { name: 'AI Trading' })).toHaveAttribute('href', '/')
  })
})

describe('getting started', () => {
  const strategy = { id: 's1', name: 'Mine', status: 'draft' }

  function renderSteps() {
    return render(
      <MemoryRouter>
        <GettingStarted />
      </MemoryRouter>,
    )
  }

  it('ticks off finished steps and points at the next one', async () => {
    tokens.set(pair)
    mockApi({
      'GET /health': [200, { ...healthOk, broker: 'configured' }],
      'GET /strategies': [200, [strategy]],
      'GET /backtests': [200, []],
    })
    renderSteps()
    expect(await screen.findByText('2 of 4 done.', { exact: false })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /Run a backtest/ })).toHaveAttribute(
      'href',
      '/backtesting',
    )
    expect(screen.queryByRole('link', { name: /Strategy Builder/ })).not.toBeInTheDocument()
  })

  it('can be hidden for good', async () => {
    tokens.set(pair)
    mockApi({
      'GET /health': [200, healthOk],
      'GET /strategies': [200, []],
      'GET /backtests': [200, []],
    })
    const { unmount } = renderSteps()
    await userEvent
      .setup()
      .click(await screen.findByRole('button', { name: 'Hide getting started' }))
    expect(screen.queryByText('Getting started')).not.toBeInTheDocument()
    unmount()
    renderSteps()
    expect(screen.queryByText('Getting started')).not.toBeInTheDocument()
  })

  it('disappears once everything is done', async () => {
    tokens.set(pair)
    const fetchMock = mockApi({
      'GET /health': [200, { ...healthOk, broker: 'configured' }],
      'GET /strategies': [200, [{ ...strategy, status: 'active' }]],
      'GET /backtests': [200, [{ id: 'b1' }]],
    })
    const { container } = renderSteps()
    await vi.waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(3))
    await new Promise((r) => setTimeout(r, 20))
    expect(container).toBeEmptyDOMElement()
  })
})
