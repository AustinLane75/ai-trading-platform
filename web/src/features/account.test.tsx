import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { tokens } from '../api/client'
import { AuthProvider } from '../auth/AuthContext'
import { mockApi, pair } from '../test/mockApi'
import { ChangePasswordPanel, DeleteAccountPanel, SignInActivityPanel } from './AccountPanels'

beforeEach(() => tokens.set(pair))
afterEach(() => {
  vi.unstubAllGlobals()
  tokens.clear()
})

const wrap = (node: React.ReactNode) =>
  render(
    <MemoryRouter initialEntries={['/settings']}>
      <AuthProvider>
        <Routes>
          <Route path="/settings" element={node} />
          <Route path="/" element={<p>Home page</p>} />
        </Routes>
      </AuthProvider>
    </MemoryRouter>,
  )

describe('change password', () => {
  it('checks the new password before sending', async () => {
    const fetchMock = mockApi({})
    wrap(<ChangePasswordPanel />)
    const u = userEvent.setup()
    await u.type(screen.getByLabelText('Current password'), 'old-password-123')
    await u.type(screen.getByLabelText(/New password/), 'a-new-password-1')
    await u.type(screen.getByLabelText('Type the new password again'), 'something-else-1')
    await u.click(screen.getByRole('button', { name: 'Change password' }))
    expect(screen.getByRole('alert')).toHaveTextContent('don’t match')
    expect(fetchMock.mock.calls.some(([url]) => String(url).endsWith('/auth/password'))).toBe(false)
  })

  it('changes it and says other devices were signed out', async () => {
    const fetchMock = mockApi({ 'POST /auth/password': [200, { ...pair, access_token: 'new' }] })
    wrap(<ChangePasswordPanel />)
    const u = userEvent.setup()
    await u.type(screen.getByLabelText('Current password'), 'old-password-123')
    await u.type(screen.getByLabelText(/New password/), 'a-new-password-1')
    await u.type(screen.getByLabelText('Type the new password again'), 'a-new-password-1')
    await u.click(screen.getByRole('button', { name: 'Change password' }))
    expect(await screen.findByRole('status')).toHaveTextContent('Every other device')
    const call = fetchMock.mock.calls.find(([url]) => String(url).endsWith('/auth/password'))
    expect(JSON.parse(String(call?.[1]?.body))).toEqual({
      current_password: 'old-password-123',
      new_password: 'a-new-password-1',
    })
    expect(screen.getByLabelText('Current password')).toHaveValue('')
  })

  it('shows a wrong current password', async () => {
    mockApi({ 'POST /auth/password': [400, { detail: 'Your current password is incorrect' }] })
    wrap(<ChangePasswordPanel />)
    const u = userEvent.setup()
    await u.type(screen.getByLabelText('Current password'), 'nope')
    await u.type(screen.getByLabelText(/New password/), 'a-new-password-1')
    await u.type(screen.getByLabelText('Type the new password again'), 'a-new-password-1')
    await u.click(screen.getByRole('button', { name: 'Change password' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('incorrect')
  })
})

describe('delete account', () => {
  it('needs the password and a confirmation, then goes home signed out', async () => {
    mockApi({ 'POST /auth/delete-account': [204, null] })
    wrap(<DeleteAccountPanel />)
    const u = userEvent.setup()
    await u.click(screen.getByRole('button', { name: /Delete my account/ }))
    const go = screen.getByRole('button', { name: 'Delete account forever' })
    expect(go).toBeDisabled()
    await u.type(screen.getByLabelText('Your password'), 'my-password-123')
    expect(go).toBeDisabled()
    await u.click(screen.getByLabelText(/I understand/))
    await u.click(go)
    expect(await screen.findByText('Home page')).toBeInTheDocument()
    expect(tokens.hasAccessToken()).toBe(false)
  })
})

describe('sign-in activity', () => {
  it('lists events in plain English and flags failures', async () => {
    mockApi({
      'GET /me/security-events': [
        200,
        [
          {
            kind: 'login_failed',
            ip: '203.0.113.9',
            user_agent: 'Mozilla/5.0 (Windows NT 10.0) Chrome/130.0 Safari/537.36',
            created_at: '2026-12-29T15:00:00Z',
          },
          {
            kind: 'login',
            ip: '127.0.0.1',
            user_agent: 'Mozilla/5.0 (Macintosh; Intel Mac OS X 15_2) Version/18.2 Safari/605.1.15',
            created_at: '2026-12-29T14:00:00Z',
          },
        ],
      ],
    })
    wrap(<SignInActivityPanel />)
    expect(await screen.findByText('Wrong password')).toHaveClass('text-loss')
    expect(screen.getByText('Chrome on Windows')).toBeInTheDocument()
    expect(screen.getByText('Safari on Mac')).toBeInTheDocument()
  })
})
