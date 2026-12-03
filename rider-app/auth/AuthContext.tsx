import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { isAxiosError } from 'axios'
import { api } from '../lib/api'
import { setUnauthorizedHandler } from '../lib/api'
import { clearToken, restoreToken, saveToken } from '../lib/token'
import type { LoginResponse, Rider } from '../lib/types'

type AuthContextValue = {
  rider: Rider | null
  loading: boolean
  sessionError: string | null
  login: (phone: string, password: string) => Promise<void>
  logout: () => Promise<void>
  refreshProfile: () => Promise<void>
  retrySession: () => Promise<void>
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: React.PropsWithChildren) {
  const [rider, setRider] = useState<Rider | null>(null)
  const [loading, setLoading] = useState(true)
  const [sessionError, setSessionError] = useState<string | null>(null)

  const refreshProfile = useCallback(async () => {
    const { data } = await api.get<Rider>('/auth/rider/profile/')
    setRider(data)
    setSessionError(null)
  }, [])

  const retrySession = useCallback(async () => {
    setSessionError(null)
    try {
      await refreshProfile()
    } catch (error) {
      if (isAxiosError(error) && [401, 403].includes(error.response?.status ?? 0)) {
        await clearToken()
        setRider(null)
        setSessionError('Your saved session has expired. Sign in again.')
        return
      }
      setSessionError('Your session could not be refreshed. Check the network and retry.')
    }
  }, [refreshProfile])

  useEffect(() => {
    let active = true
    setUnauthorizedHandler(() => {
      void clearToken().then(
        () => {
          setRider(null)
          setSessionError('Your session has expired. Sign in again.')
        },
        () => {
          setRider(null)
          setSessionError('Your session expired, but local session cleanup failed.')
        },
      )
    })
    void (async () => {
      try {
        const token = await restoreToken()
        if (token) {
          try {
            await refreshProfile()
          } catch (error) {
            if (isAxiosError(error) && [401, 403].includes(error.response?.status ?? 0)) {
              await clearToken()
            } else if (active) {
              setSessionError('Could not reconnect to Easybox. Your saved session is retained.')
            }
          }
        }
      } catch {
        if (active) setSessionError('Could not read the saved session. Please sign in again.')
      } finally {
        if (active) setLoading(false)
      }
    })()
    return () => {
      active = false
      setUnauthorizedHandler(null)
    }
  }, [refreshProfile])

  const login = useCallback(async (phone: string, password: string) => {
    const { data } = await api.post<LoginResponse>('/auth/login/', {
      phone_number: phone.trim(),
      password,
    })
    if (data.user.role !== 'RIDER') {
      throw new Error('This account is not registered as an Easybox rider.')
    }
    await saveToken(data.token)
    await refreshProfile()
  }, [refreshProfile])

  const logout = useCallback(async () => {
    try {
      await api.post('/auth/logout/')
    } finally {
      await clearToken()
      setRider(null)
    }
  }, [])

  const value = useMemo(
    () => ({ rider, loading, sessionError, login, logout, refreshProfile, retrySession }),
    [rider, loading, sessionError, login, logout, refreshProfile, retrySession],
  )
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth must be used within AuthProvider')
  return context
}
