import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import {
  BarChart3,
  Bell,
  ClipboardCheck,
  LayoutDashboard,
  LogOut,
  PackageCheck,
  PlugZap,
  ScrollText,
  Settings,
  Truck,
  UserCog,
  Users,
  Store,
} from 'lucide-react'
import { EasyboxLogo } from '../brand/EasyboxLogo'
import { useAuth } from '../../auth/useAuth'

const superAdminNav = [
  { to: '/super-admin', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/super-admin/vendors', label: 'Vendors', icon: Users },
  { to: '/super-admin/orders', label: 'Orders', icon: PackageCheck },
  { to: '/super-admin/branches', label: 'Branches', icon: Store },
  { to: '/super-admin/riders', label: 'Riders', icon: Truck },
  { to: '/super-admin/rider-performance', label: 'Rider performance', icon: BarChart3 },
  { to: '/super-admin/dispatchers', label: 'Dispatchers', icon: UserCog },
  { to: '/super-admin/reports', label: 'Reports', icon: BarChart3 },
  { to: '/super-admin/integrations', label: 'Integrations', icon: PlugZap },
  { to: '/super-admin/audit', label: 'Audit logs', icon: ScrollText },
  { to: '/super-admin/users', label: 'User management', icon: UserCog },
  { to: '/super-admin/settings', label: 'Settings', icon: Settings },
]

const vendorNav = [
  { to: '/vendor', label: 'Vendor dashboard', icon: LayoutDashboard },
  { to: '/vendor/orders', label: 'Own orders', icon: PackageCheck },
  { to: '/vendor/dispatchers', label: 'Own dispatchers', icon: Users },
  { to: '/vendor/operations', label: 'Vendor operations', icon: ClipboardCheck },
]

const dispatcherNav = [
  { to: '/dispatcher/orders', label: 'Own vendor orders', icon: PackageCheck },
  { to: '/dispatcher/orders/new', label: 'Create order', icon: PackageCheck },
  { to: '/dispatcher/orders/edit', label: 'Edit orders', icon: ClipboardCheck },
  { to: '/dispatcher/fulfilment', label: 'Fulfilment', icon: Truck },
]

const riderNav = [
  { to: '/rider/orders/assigned', label: 'Assigned orders', icon: PackageCheck },
  { to: '/rider/orders/deliveries', label: 'Delivery updates', icon: Truck },
  { to: '/rider/history', label: 'Completed — 7 days', icon: ClipboardCheck },
]

export function AppShell() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()

  const navItems = user?.role === 'SUPER_ADMIN'
    ? superAdminNav
    : user?.role === 'VENDOR_ADMIN'
      ? vendorNav
      : user?.role === 'DISPATCHER'
        ? dispatcherNav
        : riderNav

  async function signOut() {
    await logout()
    navigate('/login', { replace: true })
  }

  const initials = user
    ? `${user.first_name?.[0] ?? ''}${user.last_name?.[0] ?? ''}`.toUpperCase()
    : 'EB'

  return (
    <div className="min-h-screen bg-[#F7F7F8] lg:grid lg:grid-cols-[272px_1fr]">
      <aside className="border-b border-[#372553] bg-[#21133D] px-4 py-4 text-white lg:min-h-screen lg:border-b-0 lg:border-r lg:px-5 lg:py-7">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <EasyboxLogo inverse compact />
          </div>
          <Truck className="h-5 w-5 text-gray-400 lg:hidden" />
        </div>
        <nav className="mt-5 flex gap-2 overflow-x-auto lg:mt-9 lg:flex-col">
          {navItems.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              className={({ isActive }) => `flex min-w-fit items-center gap-3 rounded-xl border-l-2 px-3 py-2.5 text-sm font-semibold transition-colors ${isActive ? 'border-[#FF4AAE] bg-white/10 text-white' : 'border-transparent text-violet-200 hover:bg-white/5 hover:text-white'}`}
            >
              <Icon className="h-4 w-4" />
              {label}
            </NavLink>
          ))}
        </nav>
      </aside>

      <div className="min-w-0">
        <header className="flex h-[72px] items-center justify-between border-b border-[#E8E5EC] bg-white px-4 sm:px-6 lg:px-8">
          <div>
            <p className="text-sm font-black text-[#21133D]">Operations command centre</p>
            <p className="hidden text-xs text-slate-500 sm:block">Easybox Logistics platform</p>
          </div>
          <div className="flex items-center gap-2">
            <button className="grid h-10 w-10 place-items-center rounded-lg text-gray-500 hover:bg-gray-100" aria-label="Notifications">
              <Bell className="h-5 w-5" />
            </button>
            <div className="hidden text-right sm:block">
              <p className="text-sm font-semibold text-[#111111]">{user ? `${user.first_name} ${user.last_name}` : ''}</p>
              <p className="text-xs text-gray-500">{user?.role.replaceAll('_', ' ')}</p>
            </div>
            <span className="grid h-9 w-9 place-items-center rounded-full bg-pink-50 text-xs font-black text-[#C80078] ring-4 ring-pink-50/60">{initials}</span>
            <button onClick={signOut} className="grid h-10 w-10 place-items-center rounded-lg text-gray-500 hover:bg-gray-100" aria-label="Logout">
              <LogOut className="h-5 w-5" />
            </button>
          </div>
        </header>
        <main className="p-4 sm:p-6 lg:p-8">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
