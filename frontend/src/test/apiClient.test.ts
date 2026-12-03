import { AxiosError, type AxiosAdapter } from 'axios'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import { apiClient } from '../lib/apiClient'

describe('API client authentication headers', () => {
  beforeEach(() => {
    localStorage.clear()
  })

  afterEach(() => {
    localStorage.clear()
  })

  it('does not attach a stored token to login and OTP requests', async () => {
    localStorage.setItem('easybox.auth.token', 'expired-token')
    const authorizationHeaders: unknown[] = []
    const adapter: AxiosAdapter = async (config) => {
      authorizationHeaders.push(config.headers.get('Authorization'))
      return {
        data: {},
        status: 200,
        statusText: 'OK',
        headers: {},
        config,
      }
    }

    await apiClient.post('/auth/login/', {}, { adapter })
    await apiClient.post('/auth/verify-otp/', {}, { adapter })
    await apiClient.post('/auth/resend-otp/', {}, { adapter })

    expect(authorizationHeaders).toEqual([undefined, undefined, undefined])
    expect(localStorage.getItem('easybox.auth.token')).toBe('expired-token')
  })

  it('continues to attach a stored token to protected API requests', async () => {
    localStorage.setItem('easybox.auth.token', 'valid-token')
    let authorization: unknown
    const adapter: AxiosAdapter = async (config) => {
      authorization = config.headers.get('Authorization')
      return {
        data: {},
        status: 200,
        statusText: 'OK',
        headers: {},
        config,
      }
    }

    await apiClient.get('/auth/me/', { adapter })

    expect(authorization).toBe('Token valid-token')
  })

  it('does not clear a stored token for a public auth endpoint response', async () => {
    localStorage.setItem('easybox.auth.token', 'existing-token')
    const adapter: AxiosAdapter = async (config) => {
      throw new AxiosError('Unauthorized', 'ERR_BAD_REQUEST', config, undefined, {
        data: { detail: 'Unauthorized' },
        status: 401,
        statusText: 'Unauthorized',
        headers: {},
        config,
      })
    }

    await expect(apiClient.post('/auth/login/', {}, { adapter })).rejects.toMatchObject({
      response: { status: 401 },
    })
    expect(localStorage.getItem('easybox.auth.token')).toBe('existing-token')
  })
})
