import type { AuthUser } from './types'

export function userQueryScope(user: AuthUser | null | undefined) {
  return [
    user?.id ?? 'anonymous',
    user?.vendor?.id ?? 'platform',
    user?.role ?? 'anonymous',
  ] as const
}
