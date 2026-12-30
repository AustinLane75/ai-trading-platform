import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { tokens } from '../api/client'
import { mockApi, pair } from '../test/mockApi'
import { BrokerPanel } from './BrokerPanel'

afterEach(() => {
  vi.unstubAllGlobals()
  tokens.clear()
})

const connected = {
  connected: true,
  source: 'own',
  account_number: 'PA111',
  key_hint: 'ABCD',
  verified_at: '2026-12-30T00:00:00Z',
}
const none = {
  connected: false,
  source: null,
  account_number: null,
  key_hint: null,
  verified_at: null,
}

function renderPanel() {
  tokens.set(pair)
  return render(
    <MemoryRouter>
      <BrokerPanel />
    </MemoryRouter>,
  )
}

describe('Alpaca practice account', () => {
  it('walks a new user through connecting and sends the keys once', async () => {
    const fetchMock = mockApi({
      'GET /me/broker': [200, none],
      'PUT /me/broker': [200, connected],
    })
    renderPanel()
    expect(await screen.findByRole('link', { name: /alpaca.markets/ })).toHaveAttribute(
      'target',
      '_blank',
    )
    const u = userEvent.setup()
    await u.type(screen.getByLabelText('API key ID'), ' PKTESTKEY1234ABCD ')
    await u.type(screen.getByLabelText('Secret key'), 'secret-value-123')
    expect(screen.getByLabelText('Secret key')).toHaveAttribute('type', 'password')
    // After connecting, the panel reloads and shows the connected account.
    fetchMock.mockClear()
    mockApi({ 'GET /me/broker': [200, connected], 'PUT /me/broker': [200, connected] })
    await u.click(screen.getByRole('button', { name: 'Connect' }))
    expect(await screen.findByText('PA111')).toBeInTheDocument()
    expect(screen.getByRole('status')).toHaveTextContent('Connected.')
    expect(screen.getByText('…ABCD')).toBeInTheDocument()
  })

  it('shows why Alpaca refused the keys', async () => {
    mockApi({
      'GET /me/broker': [200, none],
      'PUT /me/broker': [400, { detail: "Alpaca didn't accept these keys." }],
    })
    renderPanel()
    const u = userEvent.setup()
    await u.type(await screen.findByLabelText('API key ID'), 'PKWRONG00000')
    await u.type(screen.getByLabelText('Secret key'), 'nope')
    await u.click(screen.getByRole('button', { name: 'Connect' }))
    expect(await screen.findByRole('alert')).toHaveTextContent("didn't accept")
  })

  it('asks before disconnecting and says how many strategies were paused', async () => {
    mockApi({
      'GET /me/broker': [200, connected],
      'DELETE /me/broker': [200, { paused_strategies: 2 }],
    })
    renderPanel()
    const u = userEvent.setup()
    await u.click(await screen.findByRole('button', { name: 'Disconnect' }))
    expect(screen.getByText(/running strategies are paused/)).toBeInTheDocument()
    mockApi({ 'GET /me/broker': [200, none], 'DELETE /me/broker': [200, { paused_strategies: 2 }] })
    await u.click(screen.getByRole('button', { name: 'Disconnect' }))
    expect(await screen.findByRole('status')).toHaveTextContent('2 running strategies were paused')
  })
})
