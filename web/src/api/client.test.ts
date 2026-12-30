import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, request, tokens } from './client'
import { mockApi, pair } from '../test/mockApi'

afterEach(() => {
  vi.unstubAllGlobals()
  tokens.clear()
})

describe('request', () => {
  it('refreshes once on 401 and retries the request', async () => {
    tokens.set({ ...pair, access_token: 'expired' })
    let calls = 0
    const seen: (string | null)[] = []
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = input.toString()
      seen.push(new Headers(init?.headers).get('Authorization'))
      if (url.endsWith('/auth/refresh'))
        return new Response(JSON.stringify({ ...pair, access_token: 'fresh' }))
      calls += 1
      return calls === 1
        ? new Response(JSON.stringify({ detail: 'Not authenticated' }), { status: 401 })
        : new Response(JSON.stringify({ ok: true }))
    })
    vi.stubGlobal('fetch', fetchMock)

    await expect(request('/me')).resolves.toEqual({ ok: true })
    expect(seen.at(-1)).toBe('Bearer fresh')
  })

  it('does not try to refresh when there was no session', async () => {
    const fetchMock = mockApi({ 'GET /me': [401, { detail: 'Not authenticated' }] })
    await expect(request('/me')).rejects.toBeInstanceOf(ApiError)
    expect(fetchMock).toHaveBeenCalledTimes(1)
  })

  it('raises ApiError with the server message', async () => {
    mockApi({ 'GET /me': [403, { detail: 'Nope' }] })
    await expect(request('/me')).rejects.toEqual(new ApiError(403, 'Nope'))
  })
})
