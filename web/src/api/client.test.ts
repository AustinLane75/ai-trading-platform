import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, request, tokens } from './client'
import { mockApi, pair } from '../test/mockApi'

afterEach(() => {
  vi.unstubAllGlobals()
  tokens.clear()
})

describe('request', () => {
  it('refreshes once on 401 and retries the request', async () => {
    tokens.setPair({ ...pair, access_token: 'expired', refresh_token: 'r1' })
    let calls = 0
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = input.toString()
      if (url.endsWith('/auth/refresh'))
        return new Response(JSON.stringify({ ...pair, refresh_token: 'r2' }))
      calls += 1
      return calls === 1
        ? new Response(JSON.stringify({ detail: 'Not authenticated' }), { status: 401 })
        : new Response(JSON.stringify({ ok: true }))
    })
    vi.stubGlobal('fetch', fetchMock)

    await expect(request('/me')).resolves.toEqual({ ok: true })
    expect(tokens.refreshToken()).toBe('r2')
  })

  it('raises ApiError with the server message', async () => {
    mockApi({ 'GET /me': [403, { detail: 'Nope' }] })
    await expect(request('/me')).rejects.toEqual(new ApiError(403, 'Nope'))
  })
})
