import { createContext } from 'react'
import type { AuthUser, LoginResult, OTPChallenge } from './types'

export type LoginCredentials =
  | { method: 'email'; email: string; password: string }
  | { method: 'phone'; phone_number: string; password: string }

export type AuthContextValue = {
  user: AuthUser | null
  isLoading: boolean
  otpChallenge: OTPChallenge | null
  login: (credentials: LoginCredentials) => Promise<LoginResult>
  verifyOtp: (otp: string) => Promise<AuthUser>
  resendOtp: () => Promise<string>
  logout: () => Promise<void>
}

export const AuthContext = createContext<AuthContextValue | null>(null)
