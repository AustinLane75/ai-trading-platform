import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { tokens } from './api/client'
import { AppRoutes } from './App'
import { AuthProvider } from './auth/AuthContext'
import { NAV_ITEMS } from './routes/nav'
import { healthOk, mockApi, pair, user } from './test/mockApi'

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </MemoryRouter>,
  )
}

afterEach(() => {
  vi.unstubAllGlobals()
  tokens.clear()
})

describe('app shell', () => {
  it('shows signed-out visitors the public front page', async () => {
    mockApi({})
    renderAt('/')
    expect(
      await screen.findByRole('heading', { name: /Find out if your trading idea actually works/ }),
    ).toBeInTheDocument()
    expect(screen.getAllByRole('link', { name: 'Sign in' })[0]).toHaveAttribute('href', '/login')
  })

  it('sends signed-out visitors on other pages to the sign-in page', async () => {
    mockApi({})
    renderAt('/portfolio')
    expect(await screen.findByRole('heading', { name: 'Sign in' })).toBeInTheDocument()
    expect(screen.getByText('Paper account')).toBeInTheDocument()
  })

  it('signs in and shows every navigation item and the paper badge', async () => {
    mockApi({
      'POST /auth/login': [200, pair],
      'GET /me': [200, user],
      'GET /health': [200, healthOk],
    })
    renderAt('/login')
    const u = userEvent.setup()
    await u.type(await screen.findByLabelText('Email'), user.email)
    await u.type(screen.getByLabelText('Password'), 'correct-horse-battery')
    await u.click(screen.getByRole('button', { name: 'Sign in' }))

    const nav = await screen.findByRole('navigation', { name: 'Main' })
    for (const item of NAV_ITEMS) {
      expect(nav).toHaveTextContent(item.label)
    }
    expect(screen.getByText('Paper account')).toBeInTheDocument()
    expect(await screen.findByText('API online')).toBeInTheDocument()
    expect(tokens.hasAccessToken()).toBe(true)
    expect(localStorage.length).toBe(0) // nothing sensitive stored in the browser
  })

  it('shows the API error message when sign-in fails', async () => {
    mockApi({ 'POST /auth/login': [401, { detail: 'Incorrect email or password' }] })
    renderAt('/login')
    const u = userEvent.setup()
    await u.type(await screen.findByLabelText('Email'), user.email)
    await u.type(screen.getByLabelText('Password'), 'wrong')
    await u.click(screen.getByRole('button', { name: 'Sign in' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Incorrect email or password')
  })

  it('checks password length before calling the API on register', async () => {
    const fetchMock = mockApi({})
    renderAt('/register')
    const u = userEvent.setup()
    await u.type(await screen.findByLabelText('Email'), user.email)
    await u.type(screen.getByLabelText('Password'), 'short')
    await u.click(screen.getByRole('button', { name: 'Create account' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('at least 12 characters')
    expect(fetchMock).not.toHaveBeenCalledWith('/api/v1/auth/register', expect.anything())
  })

  it('resumes a session from the sign-in cookie', async () => {
    const fetchMock = mockApi({
      'POST /auth/refresh': [200, pair],
      'GET /me': [200, user],
      'GET /health': [200, healthOk],
    })
    renderAt('/portfolio')
    expect(await screen.findByRole('heading', { name: 'Portfolio' })).toBeInTheDocument()
    expect(screen.getByText(user.email)).toBeInTheDocument()
    const refresh = fetchMock.mock.calls.find(([url]) => String(url).endsWith('/auth/refresh'))
    expect(new Headers(refresh?.[1]?.headers).get('X-CSRF-Protection')).toBe('1')
  })

  it('clears a refresh token left in storage by older versions', async () => {
    localStorage.setItem('atp.refresh_token', 'old')
    mockApi({})
    renderAt('/portfolio')
    expect(await screen.findByRole('heading', { name: 'Sign in' })).toBeInTheDocument()
    expect(localStorage.getItem('atp.refresh_token')).toBeNull()
  })
})
