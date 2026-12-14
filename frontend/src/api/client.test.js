import { afterEach, beforeEach, describe, expect, test, vi } from 'vitest'

import { apiFetch, setTokens } from './client'

function mockFetchOnce(body, init = {}) {
  const fetchMock = vi.fn(() =>
    Promise.resolve(
      new Response(JSON.stringify(body), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
        ...init,
      }),
    ),
  )
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

describe('apiFetch', () => {
  beforeEach(() => {
    localStorage.clear()
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  test('does not send a stored access token on the login request', async () => {
    setTokens({ access: 'stale-invalid-token', refresh: 'stale-refresh' })
    const fetchMock = mockFetchOnce({ access: 'new', refresh: 'new', user: {} })

    await apiFetch('/auth/login/', { method: 'POST', body: '{}' })

    const [, requestInit] = fetchMock.mock.calls[0]
    expect(requestInit.headers.Authorization).toBeUndefined()
  })

  test('does not send a stored access token on the Google login request', async () => {
    setTokens({ access: 'stale-invalid-token', refresh: 'stale-refresh' })
    const fetchMock = mockFetchOnce({ access: 'new', refresh: 'new', user: {} })

    await apiFetch('/auth/google/', { method: 'POST', body: '{}' })

    const [, requestInit] = fetchMock.mock.calls[0]
    expect(requestInit.headers.Authorization).toBeUndefined()
  })

  test('sends the stored access token on regular authenticated requests', async () => {
    setTokens({ access: 'valid-token', refresh: 'valid-refresh' })
    const fetchMock = mockFetchOnce({ results: [] })

    await apiFetch('/decks/')

    const [, requestInit] = fetchMock.mock.calls[0]
    expect(requestInit.headers.Authorization).toBe('Bearer valid-token')
  })
})
