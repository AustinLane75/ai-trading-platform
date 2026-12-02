import { vi } from 'vitest'

/** Replace fetch with a fake API. `routes` maps "METHOD /path" to [status, body]. */
export function mockApi(routes: Record<string, [number, unknown]>) {
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = typeof input === 'string' ? input : input.toString()
    const key = `${init?.method ?? 'GET'} ${url.replace('/api/v1', '')}`
    const [status, body] = routes[key] ?? [404, { detail: `No mock for ${key}` }]
    return new Response(status === 204 ? null : JSON.stringify(body), {
      status,
      headers: { 'Content-Type': 'application/json' },
    })
  })
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

export const healthOk = { status: 'ok', database: 'ok', trading_mode: 'paper', version: '0.1.0' }
export const user = { id: 'u1', email: 'austin@example.com', created_at: '2026-12-02T00:00:00Z' }
export const pair = { access_token: 'a', refresh_token: 'r', token_type: 'bearer', expires_in: 900 }
