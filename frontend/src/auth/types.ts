export type UserRole =
  | 'SUPER_ADMIN'
  | 'VENDOR_ADMIN'
  | 'DISPATCHER'
  | 'RIDER'

export type AuthUser = {
  id: string
  phone_number: string
  email: string | null
  first_name: string
  last_name: string
  role: UserRole
  vendor?: { id: string; business_name: string } | null
}

export type OTPChallenge = {
  challengeId: string
  message: string
}

export type LoginResult =
  | { kind: 'authenticated'; user: AuthUser }
  | { kind: 'otp_required'; challenge: OTPChallenge }
