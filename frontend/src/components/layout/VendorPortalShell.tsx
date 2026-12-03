import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import {
  BarChart3,
  Bell,
  ChevronDown,
  ClipboardList,
  LayoutDashboard,
  LogOut,
  Menu,
  PackagePlus,
  Settings,
  Store,
  Truck,
  Users,
  X,
} from 'lucide-react'
import { useAuth } from '../../auth/useAuth'
import { EasyboxLogo } from '../brand/EasyboxLogo'
import { useVendorBranding } from '../../lib/tenant'
import { apiClient } from '../../lib/apiClient'
import { BranchContext, type AssignedBranch } from '../../auth/BranchContext'
import { userQueryScope } from '../../auth/queryScope'
import { BRANCH_ACCESS_REVOKED_EVENT } from '../../lib/queryClient'

const adminNav = [
  { to: '/vendor', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { to: '/vendor/orders', label: 'Orders', icon: ClipboardList },
  { to: '/vendor/orders/new', label: 'Create Order', icon: PackagePlus },
  { to: '/vendor/dispatch', label: 'Dispatch & Fulfilment', icon: Truck },
  { to: '/vendor/riders', label: 'Rider Activity', icon: Users },
  { to: '/vendor/reports', label: 'Reports & Analytics', icon: BarChart3 },
  { to: '/vendor/history', label: 'Order History', icon: ClipboardList },
  { to: '/vendor/team', label: 'Team & User Management', icon: Users },
  { to: '/vendor/branches', label: 'Branch management', icon: Store },
  { to: '/vendor/profile', label: 'Vendor Profile', icon: Store },
  { to: '/vendor/settings', label: 'Settings', icon: Settings },
  { to: '/vendor/notifications', label: 'Notifications', icon: Bell },
]

const dispatcherNav = [
  { to: '/dispatcher', label: 'Dispatch Dashboard', icon: LayoutDashboard, end: true },
  { to: '/dispatcher/orders/new', label: 'New Orders', icon: ClipboardList },
  { to: '/dispatcher/create-order', label: 'Create Order', icon: PackagePlus },
  { to: '/dispatcher/orders/processing', label: 'Processing Orders', icon: ClipboardList },
  { to: '/dispatcher/orders/ready', label: 'Ready for Dispatch', icon: Truck },
  { to: '/dispatcher/orders/queue', label: 'Rider Allocation Queue', icon: Users },
  { to: '/dispatcher/orders/out', label: 'Out for Delivery', icon: Truck },
  { to: '/dispatcher/orders/completed', label: 'Completed Deliveries', icon: ClipboardList },
  { to: '/dispatcher/orders/failed', label: 'Failed Deliveries', icon: ClipboardList },
  { to: '/dispatcher/orders/history', label: 'Order History', icon: ClipboardList },
  { to: '/dispatcher/notifications', label: 'Notifications', icon: Bell },
  { to: '/dispatcher/profile', label: 'Profile', icon: Settings },
]

export function VendorPortalShell({ dispatcher = false }: { dispatcher?: boolean }) {
  const { user, logout } = useAuth()
  const vendorAdmin = user?.role === 'VENDOR_ADMIN'
  const branchScoped = dispatcher || vendorAdmin
  const branding = useVendorBranding()
  const navigate = useNavigate()
  const [mobileOpen, setMobileOpen] = useState(false)
  const [accessMessage, setAccessMessage] = useState('')
  const queryClient = useQueryClient()
  const [selectedBranchId, setSelectedBranchId] = useState(() => branchScoped ? localStorage.getItem('easybox.selected.branch') ?? '' : '')
  const queryScope = useMemo(
    () => userQueryScope(user),
    [user?.id, user?.role, user?.vendor?.id],
  )
  const assignedBranches = useQuery({
    queryKey: ['available-branches', ...queryScope],
    queryFn: async () => (await apiClient.get<AssignedBranch[]>(
      dispatcher ? '/vendors/assigned-branches/' : '/vendors/configuration/branches/',
    )).data,
    enabled: branchScoped,
    refetchInterval: dispatcher ? 5000 : false,
    refetchOnWindowFocus: true,
  })
  const branches = useMemo(
    () => (assignedBranches.data ?? []).filter((branch) => !dispatcher || branch.status === 'ACTIVE'),
    [assignedBranches.data, dispatcher],
  )
  const refetchBranches = assignedBranches.refetch
  const previousBranches = useRef<AssignedBranch[]>([])

  const clearBranchCache = useCallback((branchId: string) => {
    queryClient.removeQueries({ predicate: (query) =>
      query.queryKey.includes(branchId) || query.meta?.branchId === branchId,
    })
    queryClient.setQueriesData<AssignedBranch[]>({ queryKey: ['available-branches', ...queryScope] }, (branches) =>
      branches?.filter((branch) => branch.id !== branchId),
    )
  }, [queryClient, queryScope])

  const handleBranchAccessRevoked = useCallback((branchId: string) => {
    clearBranchCache(branchId)
    setAccessMessage('Branch access changed. Your available branches have been refreshed.')
    if (selectedBranchId === branchId) {
      setSelectedBranchId('')
      localStorage.removeItem('easybox.selected.branch')
    }
    void refetchBranches()
  }, [clearBranchCache, refetchBranches, selectedBranchId])

  useEffect(() => {
    const handleRevocation = (event: Event) => {
      const branchId = (event as CustomEvent<{ branchId?: string }>).detail?.branchId
      if (branchId) handleBranchAccessRevoked(branchId)
    }
    window.addEventListener(BRANCH_ACCESS_REVOKED_EVENT, handleRevocation)
    return () => window.removeEventListener(BRANCH_ACCESS_REVOKED_EVENT, handleRevocation)
  }, [handleBranchAccessRevoked])

  useEffect(() => {
    if (!branchScoped || !assignedBranches.data) return
    const currentBranches = branches
    const currentIds = new Set(currentBranches.map((branch) => branch.id))
    const revokedBranches = previousBranches.current.filter((branch) => !currentIds.has(branch.id))
    revokedBranches.forEach((branch) => clearBranchCache(branch.id))
    if (revokedBranches.length && dispatcher) {
      setAccessMessage('Branch access changed. Your available branches have been refreshed.')
    }
    previousBranches.current = currentBranches
    const validSelection = currentBranches.some((branch) => branch.id === selectedBranchId)
    const fallbackBranch = currentBranches.find((branch) => branch.status === 'ACTIVE') ?? currentBranches[0]
    const nextSelection = validSelection ? selectedBranchId : fallbackBranch?.id ?? ''
    if (nextSelection !== selectedBranchId) setSelectedBranchId(nextSelection)
    if (nextSelection) localStorage.setItem('easybox.selected.branch', nextSelection)
    else localStorage.removeItem('easybox.selected.branch')
  }, [branchScoped, dispatcher, assignedBranches.data, branches, selectedBranchId])

  async function switchBranch(branchId: string) {
    if (selectedBranchId && selectedBranchId !== branchId) clearBranchCache(selectedBranchId)
    setSelectedBranchId(branchId)
    if (branchId) localStorage.setItem('easybox.selected.branch', branchId)
    else localStorage.removeItem('easybox.selected.branch')
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: ['vendor-orders'] }),
      queryClient.invalidateQueries({ queryKey: ['vendor-summary'] }),
    ])
    setAccessMessage('')
  }
  async function refreshBranches() {
    await assignedBranches.refetch()
  }
  const vendor = branding.data
  const nav = dispatcher ? dispatcherNav : adminNav
  const name = vendor?.business_name ?? user?.vendor?.business_name ?? 'Vendor workspace'
  const status = vendor?.status ?? 'ACTIVE'

  async function signOut() {
    await logout()
    localStorage.removeItem('easybox.selected.branch')
    navigate('/login', { replace: true })
  }

  return (
    <BranchContext.Provider value={{ branches, selectedBranchId, setSelectedBranchId: switchBranch, isLoading: assignedBranches.isLoading, refreshBranches }}>
    <div className="min-h-screen bg-[#F7F7F8] lg:grid lg:grid-cols-[280px_minmax(0,1fr)]">
      {mobileOpen && <button aria-label="Close navigation" className="fixed inset-0 z-30 bg-slate-950/50 lg:hidden" onClick={() => setMobileOpen(false)} />}
      <aside className={`${mobileOpen ? 'translate-x-0' : '-translate-x-full'} fixed inset-y-0 left-0 z-40 flex w-[280px] flex-col bg-[#21133D] px-4 py-5 text-white transition-transform lg:static lg:min-h-screen lg:w-auto lg:translate-x-0 lg:px-5 lg:py-7`}>
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <EasyboxLogo inverse compact />
          </div>
          <button className="rounded-lg p-2 text-violet-200 lg:hidden" onClick={() => setMobileOpen(false)} aria-label="Close menu"><X className="h-5 w-5" /></button>
        </div>

        <section className="mt-6 rounded-xl border border-white/10 bg-white/5 p-3">
          <div className="flex items-center gap-3">
            {vendor?.logo ? <img src={vendor.logo} alt={`${name} logo`} className="h-11 w-11 rounded-lg bg-white object-contain p-1" /> : <div className="grid h-11 w-11 place-items-center rounded-lg bg-violet-200/15 text-lg font-bold text-violet-100">{name.slice(0, 1).toUpperCase()}</div>}
            <div className="min-w-0 flex-1"><p className="truncate text-sm font-bold">{name}</p><p className="text-xs text-violet-200">Vendor account</p></div>
          </div>
          <div className="mt-3 flex items-center justify-between border-t border-white/10 pt-3">
            <span className="text-xs text-violet-200">Account status</span>
            <span className={`rounded-full px-2 py-1 text-[10px] font-bold ${status === 'ACTIVE' ? 'bg-emerald-400/15 text-emerald-200' : 'bg-amber-400/15 text-amber-200'}`}>{status}</span>
          </div>
        </section>

        <nav className="mt-5 flex-1 space-y-1 overflow-y-auto">
          {nav.map(({ to, label, icon: Icon, end }) => (
            <NavLink key={to} to={to} end={end} onClick={() => setMobileOpen(false)} className={({ isActive }) => `flex items-center gap-3 rounded-xl border-l-2 px-3 py-2.5 text-[13px] font-bold transition-colors ${isActive ? 'border-[#FF4AAE] bg-white/12 text-white shadow-sm' : 'border-transparent text-violet-200 hover:bg-white/7 hover:text-white'}`}>
              <Icon className="h-4 w-4 shrink-0" />{label}
              {label === 'Notifications' && <span className="ml-auto rounded-full bg-white/10 px-2 py-0.5 text-[10px]">—</span>}
            </NavLink>
          ))}
        </nav>

        <div className="mt-4 border-t border-white/10 pt-4">
          <div className="mb-3 flex items-center gap-3 px-2">
            <span className="grid h-9 w-9 place-items-center rounded-full bg-violet-200/15 text-xs font-bold">{`${user?.first_name?.[0] ?? ''}${user?.last_name?.[0] ?? ''}`}</span>
            <div className="min-w-0 flex-1"><p className="truncate text-xs font-semibold">{user?.first_name} {user?.last_name}</p><p className="text-[10px] text-violet-200">{dispatcher ? 'Dispatcher' : 'Vendor Admin'}</p></div>
            <ChevronDown className="h-4 w-4 text-violet-300" />
          </div>
          <button onClick={signOut} className="flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-sm text-violet-200 hover:bg-white/7 hover:text-white"><LogOut className="h-4 w-4" />Logout</button>
        </div>
      </aside>

      <div className="min-w-0">
        <header className="sticky top-0 z-20 flex h-[72px] items-center justify-between border-b border-[#E8E5EC] bg-white/95 px-4 backdrop-blur sm:px-6 lg:px-8">
          <div className="flex items-center gap-3">
            <button onClick={() => setMobileOpen(true)} className="grid h-9 w-9 place-items-center rounded-lg text-slate-600 hover:bg-violet-50 lg:hidden" aria-label="Open menu"><Menu className="h-5 w-5" /></button>
            <div><p className="text-sm font-black text-[#21133D]">{name}</p><p className="hidden text-xs text-slate-500 sm:block">Easybox operations workspace</p></div>
          </div>
          <div className="flex items-center gap-3">
            {branchScoped && <label className="flex items-center gap-2 text-xs font-medium text-slate-600"><span className="hidden sm:inline">Branch</span><select aria-label="Select branch" value={selectedBranchId} disabled={assignedBranches.isLoading || branches.length === 0} onChange={(event) => void switchBranch(event.target.value)} className="h-9 max-w-44 rounded-lg border border-violet-200 bg-white px-2 text-xs text-slate-800"><option value="">{assignedBranches.isLoading ? 'Loading…' : dispatcher ? 'No assigned branches' : 'No branches available'}</option>{branches.map((branch) => <option key={branch.id} value={branch.id}>{branch.name}{branch.status === 'INACTIVE' ? ' · Suspended' : ''}</option>)}</select></label>}
            <button className="relative grid h-9 w-9 place-items-center rounded-lg text-violet-700 hover:bg-violet-50" aria-label="Notifications"><Bell className="h-5 w-5" /></button>
            <div className="hidden text-right sm:block"><p className="text-sm font-semibold text-slate-800">{user?.first_name} {user?.last_name}</p><p className="text-[11px] text-slate-500">{dispatcher ? 'Dispatcher' : 'Vendor Admin'}</p></div>
            <span className="grid h-9 w-9 place-items-center rounded-full bg-violet-100 text-xs font-bold text-violet-800">{`${user?.first_name?.[0] ?? ''}${user?.last_name?.[0] ?? ''}`}</span>
          </div>
        </header>
        <main className="p-4 sm:p-6 lg:p-8">{accessMessage && <p role="alert" className="mb-4 rounded-lg border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900">{accessMessage}</p>}<Outlet /></main>
      </div>
    </div>
    </BranchContext.Provider>
  )
}
