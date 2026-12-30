import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { AppRoutes } from '../App'
import { AuthProvider } from '../auth/AuthContext'
import { CrashScreen } from '../components/CrashScreen'
import { mockApi } from '../test/mockApi'

afterEach(() => vi.restoreAllMocks())

function Broken(): never {
  throw new Error('boom')
}

describe('crash screen', () => {
  it('replaces a crashed page with a calm message and a reload button', () => {
    const logged = vi.spyOn(console, 'error').mockImplementation(() => {})
    render(
      <CrashScreen>
        <Broken />
      </CrashScreen>,
    )
    expect(screen.getByRole('heading', { name: 'Something went wrong' })).toBeInTheDocument()
    expect(screen.getByText(/paper trades are safe/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Reload the page' })).toBeInTheDocument()
    expect(logged).toHaveBeenCalled()
  })

  it('shows the page itself when nothing breaks', () => {
    render(
      <CrashScreen>
        <p>All good</p>
      </CrashScreen>,
    )
    expect(screen.getByText('All good')).toBeInTheDocument()
  })
})

describe('help page', () => {
  it('is public and opens an answer when its question is clicked', async () => {
    mockApi({})
    render(
      <MemoryRouter initialEntries={['/help']}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>,
    )
    expect(await screen.findByRole('heading', { name: 'Help', level: 1 })).toBeInTheDocument()
    const question = screen.getByText('How do I stop everything at once?')
    const details = question.closest('details')!
    expect(details.open).toBe(false)
    await userEvent.click(question)
    expect(details.open).toBe(true)
    expect(screen.getAllByRole('link', { name: 'Help' }).length).toBeGreaterThan(0)
  })
})
