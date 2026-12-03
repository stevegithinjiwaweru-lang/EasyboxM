import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type PropsWithChildren,
} from 'react'
import axios from 'axios'
import { useQueryClient } from '@tanstack/react-query'
import { apiClient } from '../lib/apiClient'
import type { AuthUser, LoginResult, OTPChallenge } from './types'
import { AuthContext, type LoginCredentials } from './context'

const TOKEN_KEY = 'easybox.auth.token'

function errorMessage(error: unknown, fallback: string) {
  if (axios.isAxiosError(error) || (typeof error === 'object' && error !== null && 'response' in error)) {
    const axiosError = error as { response?: { data?: unknown }; code?: string }
    const data = axiosError.response?.data as { detail?: string; message?: string; [key: string]: unknown } | undefined
    if (typeof data?.detail === 'string') return data.detail
    if (typeof data?.message === 'string') return data.message

    for (const value of Object.values(data ?? {})) {
      if (typeof value === 'string') return value
      if (Array.isArray(value) && typeof value[0] === 'string') return value[0]
    }

    if (axiosError.code === 'ERR_NETWORK') return 'Unable to reach the Easybox server. Check your connection.'
  }
  return fallback
}

export function AuthProvider({ children }: PropsWithChildren) {
  const queryClient = useQueryClient()
  const [user, setUser] = useState<AuthUser | null>(null)
  const userRef = useRef<AuthUser | null>(null)
  const [isLoading, setIsLoading] = useState(() => Boolean(localStorage.getItem(TOKEN_KEY)))
  const [otpChallenge, setOtpChallenge] = useState<OTPChallenge | null>(null)

  const clearSession = useCallback(() => {
    queryClient.clear()
    userRef.current = null
    localStorage.removeItem(TOKEN_KEY)
    setUser(null)
  }, [queryClient])

  const setAuthenticatedUser = useCallback((nextUser: AuthUser) => {
    const previous = userRef.current
    if (
      !previous
      || previous.id !== nextUser.id
      || previous.role !== nextUser.role
      || previous.vendor?.id !== nextUser.vendor?.id
    ) {
      queryClient.clear()
    }
    userRef.current = nextUser
    setUser(nextUser)
  }, [queryClient])

  useEffect(() => {
    const token = localStorage.getItem(TOKEN_KEY)
    if (!token) {
      return
    }

    apiClient
      .get<AuthUser>('/auth/me/')
      .then((response) => setAuthenticatedUser(response.data))
      .catch(() => clearSession())
      .finally(() => setIsLoading(false))

    const handleUnauthorized = () => clearSession()
    window.addEventListener('easybox:unauthorized', handleUnauthorized)
    return () => window.removeEventListener('easybox:unauthorized', handleUnauthorized)
  }, [clearSession, setAuthenticatedUser])

  const login = useCallback(async (credentials: LoginCredentials): Promise<LoginResult> => {
    queryClient.clear()
    setOtpChallenge(null)
    const payload = credentials.method === 'email'
      ? { email: credentials.email.trim(), password: credentials.password }
      : { phone_number: credentials.phone_number.trim(), password: credentials.password }

    try {
      const response = await apiClient.post('/auth/login/', payload)
      if (response.data?.otp_required && typeof response.data.challenge_id === 'string') {
        const challenge: OTPChallenge = {
          challengeId: response.data.challenge_id,
          message: response.data.message ?? 'A verification code has been sent.',
        }
        setOtpChallenge(challenge)
        return { kind: 'otp_required', challenge }
      }

      if (typeof response.data?.token === 'string') {
        localStorage.setItem(TOKEN_KEY, response.data.token)
        setAuthenticatedUser(response.data.user)
        return { kind: 'authenticated', user: response.data.user }
      }

      throw new Error('The login response was not valid.')
    } catch (error) {
      throw new Error(errorMessage(error, 'Unable to sign in.'))
    }
  }, [queryClient, setAuthenticatedUser])

  const verifyOtp = useCallback(async (otp: string): Promise<AuthUser> => {
    if (!otpChallenge) throw new Error('Start login again to request a verification code.')
    try {
      const response = await apiClient.post('/auth/verify-otp/', {
        challenge_id: otpChallenge.challengeId,
        otp,
      })
      if (typeof response.data?.token !== 'string') {
        throw new Error('The verification response was not valid.')
      }
      queryClient.clear()
      localStorage.setItem(TOKEN_KEY, response.data.token)
      setAuthenticatedUser(response.data.user)
      setOtpChallenge(null)
      return response.data.user
    } catch (error) {
      throw new Error(errorMessage(error, 'Unable to verify the code.'))
    }
  }, [otpChallenge, queryClient, setAuthenticatedUser])

  const resendOtp = useCallback(async (): Promise<string> => {
    if (!otpChallenge) throw new Error('Start login again to request a verification code.')
    try {
      const response = await apiClient.post('/auth/resend-otp/', {
        challenge_id: otpChallenge.challengeId,
      })
      return response.data?.message ?? 'A new verification code has been sent.'
    } catch (error) {
      throw new Error(errorMessage(error, 'Unable to resend the code.'))
    }
  }, [otpChallenge])

  const logout = useCallback(async () => {
    const logoutRequest = apiClient.post('/auth/logout/')
    queryClient.clear()
    userRef.current = null
    setUser(null)
    try {
      await logoutRequest
    } catch (error) {
      if (!axios.isAxiosError(error) || error.response?.status !== 401) {
        // Clear the browser session even if network logout is unavailable.
      }
    } finally {
      clearSession()
      setOtpChallenge(null)
    }
  }, [clearSession, queryClient])

  const value = useMemo(
    () => ({ user, isLoading, otpChallenge, login, verifyOtp, resendOtp, logout }),
    [user, isLoading, otpChallenge, login, verifyOtp, resendOtp, logout],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

