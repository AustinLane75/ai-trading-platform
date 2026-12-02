/**
 * Small typed wrapper around fetch for our REST API.
 *
 * - Adds the access token to every request.
 * - If the API says the token expired (401), it uses the refresh token once to get
 *   a new pair and retries the request.
 *
 * Tokens: the access token lives in memory only. The refresh token is kept in
 * localStorage so you stay signed in after a reload. Before any public launch we
 * should move it to an httpOnly cookie, which scripts on the page cannot read.
 */

export const API_BASE = '/api/v1'
const REFRESH_KEY = 'atp.refresh_token'

export interface TokenPair {
  access_token: string
  refresh_token: string
  token_type: string
  expires_in: number
}

export interface User {
  id: string
  email: string
  created_at: string
}

export interface Health {
  status: string
  database: string
  trading_mode: 'paper'
  version: string
}

export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

let accessToken: string | null = null

export const tokens = {
  setPair(pair: TokenPair) {
    accessToken = pair.access_token
    localStorage.setItem(REFRESH_KEY, pair.refresh_token)
  },
  clear() {
    accessToken = null
    localStorage.removeItem(REFRESH_KEY)
  },
  refreshToken(): string | null {
    return localStorage.getItem(REFRESH_KEY)
  },
  hasAccessToken(): boolean {
    return accessToken !== null
  },
}

async function errorFrom(response: Response): Promise<ApiError> {
  let message = `Request failed (${response.status})`
  try {
    const body = await response.json()
    if (typeof body.detail === 'string') message = body.detail
    else if (Array.isArray(body.detail) && body.detail[0]?.msg) message = body.detail[0].msg
  } catch {
    // Body was not JSON; keep the generic message.
  }
  return new ApiError(response.status, message)
}

async function send(path: string, init: RequestInit): Promise<Response> {
  const headers = new Headers(init.headers)
  if (init.body) headers.set('Content-Type', 'application/json')
  if (accessToken) headers.set('Authorization', `Bearer ${accessToken}`)
  return fetch(`${API_BASE}${path}`, { ...init, headers })
}

let refreshing: Promise<boolean> | null = null

/** Swap the stored refresh token for a new pair. Concurrent callers share one request. */
export function refreshSession(): Promise<boolean> {
  const refreshToken = tokens.refreshToken()
  if (!refreshToken) return Promise.resolve(false)
  refreshing ??= (async () => {
    try {
      const response = await fetch(`${API_BASE}/auth/refresh`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ refresh_token: refreshToken }),
      })
      if (!response.ok) {
        tokens.clear()
        return false
      }
      tokens.setPair(await response.json())
      return true
    } finally {
      refreshing = null
    }
  })()
  return refreshing
}

export async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  let response = await send(path, init)
  if (response.status === 401 && tokens.refreshToken() && (await refreshSession())) {
    response = await send(path, init)
  }
  if (!response.ok) throw await errorFrom(response)
  if (response.status === 204) return undefined as T
  return (await response.json()) as T
}

export const api = {
  health: () => request<Health>('/health'),
  me: () => request<User>('/me'),
  login: (email: string, password: string) =>
    request<TokenPair>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    }),
  register: (email: string, password: string) =>
    request<User>('/auth/register', { method: 'POST', body: JSON.stringify({ email, password }) }),
  logout: (refreshToken: string) =>
    request<void>('/auth/logout', {
      method: 'POST',
      body: JSON.stringify({ refresh_token: refreshToken }),
    }),
}
