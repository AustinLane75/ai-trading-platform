import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { tokens } from '../api/client'
import { AuthProvider } from '../auth/AuthContext'
import { WaitlistPanel } from '../features/WaitlistPanel'
import { toCsv } from '../lib/waitlist'
import { mockApi } from '../test/mockApi'
import { LandingPage } from './LandingPage'

afterEach(() => {
  vi.unstubAllGlobals()
  tokens.clear()
})

function renderLanding() {
  return render(
    <MemoryRouter>
      <LandingPage />
    </MemoryRouter>,
  )
}

const thanks = { ok: true, message: "Thanks! You're on the list. We'll email you when it opens." }

describe('landing page', () => {
  it('explains the differentiators', () => {
    mockApi({})
    renderLanding()
    for (const title of [
      'A report card for every strategy',
      '“Is it still working?”',
      'Every trade explained',
      'Safety limits the AI can’t override',
    ]) {
      expect(screen.getByRole('heading', { name: title })).toBeInTheDocument()
    }
    expect(screen.getByRole('figure', { name: 'Example report card' })).toHaveTextContent('Example')
    expect(screen.getByText(/Not investment advice/)).toBeInTheDocument()
  })

  it('joins the waitlist with an email and optional interest', async () => {
    const fetchMock = mockApi({ 'POST /waitlist': [200, thanks] })
    renderLanding()
    const u = userEvent.setup()
    await u.type(screen.getByLabelText('Email address'), ' pat@example.com ')
    await u.selectOptions(screen.getByLabelText(/What interests you most/), 'testing_ideas')
    await u.click(screen.getByRole('button', { name: 'Join the waitlist' }))

    expect(await screen.findByRole('status')).toHaveTextContent("You're on the list")
    const [, init] = fetchMock.mock.calls[0]
    expect(JSON.parse(String(init?.body))).toEqual({
      email: 'pat@example.com',
      interest: 'testing_ideas',
      website: '',
    })
  })

  it('shows the error when signup fails', async () => {
    mockApi({ 'POST /waitlist': [429, { detail: 'Too many signups from here. Try again later.' }] })
    renderLanding()
    const u = userEvent.setup()
    await u.type(screen.getByLabelText('Email address'), 'pat@example.com')
    await u.click(screen.getByRole('button', { name: 'Join the waitlist' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Too many signups')
    expect(screen.getByRole('button', { name: 'Join the waitlist' })).toBeEnabled()
  })
})

describe('waitlist panel', () => {
  const summary = {
    total: 2,
    last_7_days: 1,
    by_interest: { learning: 1, not_given: 1 },
    signups: [
      { email: 'sam@example.com', interest: null, created_at: '2026-12-29T15:00:00Z' },
      { email: 'pat@example.com', interest: 'learning', created_at: '2026-12-01T15:00:00Z' },
    ],
  }

  function renderPanel() {
    return render(
      <MemoryRouter>
        <AuthProvider>
          <WaitlistPanel />
        </AuthProvider>
      </MemoryRouter>,
    )
  }

  it('shows signups to the owner', async () => {
    mockApi({ 'GET /waitlist/access': [200, { owner: true }], 'GET /waitlist': [200, summary] })
    renderPanel()
    const table = await screen.findByRole('table')
    expect(within(table).getByText('sam@example.com')).toBeInTheDocument()
    expect(within(table).getByText('Didn’t say')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Download CSV/ })).toBeInTheDocument()
  })

  it('stays hidden for everyone else', async () => {
    const fetchMock = mockApi({ 'GET /waitlist/access': [200, { owner: false }] })
    const { container } = renderPanel()
    await vi.waitFor(() => expect(fetchMock).toHaveBeenCalled())
    expect(container).toBeEmptyDOMElement()
    expect(fetchMock.mock.calls.some(([url]) => String(url).endsWith('/waitlist'))).toBe(false)
  })

  it('exports a CSV', () => {
    expect(toCsv(summary.signups as never)).toBe(
      'email,interest,signed_up_at\nsam@example.com,,2026-12-29T15:00:00Z\npat@example.com,learning,2026-12-01T15:00:00Z',
    )
  })
})
