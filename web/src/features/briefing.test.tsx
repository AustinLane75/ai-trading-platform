import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { tokens } from '../api/client'
import { mockApi, pair } from '../test/mockApi'
import { BriefingPanel } from './BriefingPanel'
import { HeadlinesPanel } from './HeadlinesPanel'

const briefing = {
  day: '2026-12-02',
  headline: 'A quiet day; the account rose about 0.5%.',
  account: ['Equity is $101,250.'],
  activity: ['No strategy decisions today.'],
  news: [
    {
      symbol: 'NVDA',
      note: 'Reports covered a new data-center chip.',
      articles: [
        { id: 7, headline: 'Nvidia unveils chip', source: 'benzinga', url: 'https://ex.com/7' },
      ],
    },
  ],
  model: 'gpt-6.2-sol',
  created_at: '2026-12-02T21:30:00Z',
}
const article = {
  id: 7,
  headline: 'Nvidia unveils chip',
  summary: '',
  source: 'benzinga',
  url: 'https://ex.com/7',
  symbols: ['NVDA'],
  published_at: '2026-12-02T18:00:00Z',
}

beforeEach(() => tokens.setPair(pair))
afterEach(() => {
  vi.unstubAllGlobals()
  tokens.clear()
})

describe('BriefingPanel', () => {
  it('offers to write one when none exists, then shows it with sources', async () => {
    const fetchMock = mockApi({
      'GET /ai/briefings/latest': [200, null],
      'POST /ai/briefings': [200, briefing],
    })
    render(<BriefingPanel />)
    expect(await screen.findByText(/No briefing yet/)).toBeInTheDocument()
    await userEvent.setup().click(screen.getByRole('button', { name: 'Write now' }))
    expect(await screen.findByText(briefing.headline)).toBeInTheDocument()
    expect(screen.getByText('Daily briefing · Dec 2, 2026')).toBeInTheDocument()
    const source = screen.getByRole('link', { name: '[1]' })
    expect(source).toHaveAttribute('href', 'https://ex.com/7')
    expect(source).toHaveAttribute('rel', 'noopener noreferrer')
    expect(screen.getByRole('button', { name: 'Rewrite' })).toBeInTheDocument()
    expect(fetchMock).toHaveBeenCalledTimes(2)
  })

  it('explains the daily limit when the request is refused', async () => {
    mockApi({
      'GET /ai/briefings/latest': [200, briefing],
      'POST /ai/briefings': [429, { detail: 'Daily AI request limit reached.' }],
    })
    render(<BriefingPanel />)
    await userEvent.setup().click(await screen.findByRole('button', { name: 'Rewrite' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Daily AI request limit')
    expect(screen.getByText(briefing.headline)).toBeInTheDocument()
  })
})

describe('HeadlinesPanel', () => {
  it('lists headlines and refreshes from Alpaca', async () => {
    const fetchMock = mockApi({
      'GET /news?limit=25': [200, [article]],
      'POST /news/refresh': [200, { symbols: 20, fetched: 1, new: 0 }],
    })
    render(<HeadlinesPanel />)
    const link = await screen.findByRole('link', { name: 'Nvidia unveils chip' })
    expect(link).toHaveAttribute('target', '_blank')
    expect(within(link.closest('li')!).getByText('NVDA')).toBeInTheDocument()
    await userEvent.setup().click(screen.getByRole('button', { name: 'Refresh headlines' }))
    await screen.findByRole('link', { name: 'Nvidia unveils chip' })
    expect(fetchMock).toHaveBeenCalledWith('/api/v1/news/refresh', expect.anything())
  })
})
