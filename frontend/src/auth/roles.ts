import type { UserRole } from './types'

export const roleHome: Record<UserRole, string> = {
  SUPER_ADMIN: '/super-admin',
  VENDOR_ADMIN: '/vendor',
  DISPATCHER: '/dispatcher',
  RIDER: '/rider',
}
