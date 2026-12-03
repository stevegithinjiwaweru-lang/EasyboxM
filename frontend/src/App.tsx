import { lazy, Suspense } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AppProviders } from './app/providers'
import { ProtectedRoute } from './components/auth/ProtectedRoute'
import { AppShell } from './components/layout/AppShell'
import { VendorPortalShell } from './components/layout/VendorPortalShell'
import { ShellPlaceholder } from './components/layout/ShellPlaceholder'
import { useAuth } from './auth/useAuth'
import { roleHome } from './auth/roles'
import { LoginPage } from './pages/LoginPage'
import { OtpPage } from './pages/OtpPage'

const SuperAdminDashboard = lazy(() => import('./pages/SuperAdminDashboard'))
const VendorManagement = lazy(() => import('./pages/VendorManagement'))
const UserManagement = lazy(() => import('./pages/UserManagement'))
const OrderManagement = lazy(() => import('./pages/OrderManagement'))
const RiderManagement = lazy(() => import('./pages/RiderManagement'))
const RiderPerformance = lazy(() => import('./pages/RiderPerformance'))
const ReportsAnalytics = lazy(() => import('./pages/ReportsAnalytics'))
const Integrations = lazy(() => import('./pages/Integrations'))
const AuditLogs = lazy(() => import('./pages/AuditLogs'))
const SuperAdminSettings = lazy(() => import('./pages/SuperAdminSettings'))
const VendorDashboard = lazy(() => import('./pages/VendorDashboard'))
const DispatcherDashboard = lazy(() => import('./pages/DispatcherDashboard'))
const VendorOrders = lazy(() => import('./pages/VendorOrders'))
const CreateVendorOrder = lazy(() => import('./pages/CreateVendorOrder'))
const VendorTeam = lazy(() => import('./pages/VendorTeam'))
const BranchManagement = lazy(() => import('./pages/BranchManagement'))
const VendorProfile = lazy(() => import('./pages/VendorProfile'))
const VendorConfiguration = lazy(() => import('./pages/VendorConfiguration'))
const VendorReports = lazy(() => import('./pages/VendorReports'))
const VendorRiderActivity = lazy(() => import('./pages/VendorRiderActivity'))
const PortalNotice = lazy(() => import('./pages/PortalNotice'))

function AuthenticatedRedirect() {
  const { user } = useAuth()
  return <Navigate to={user ? roleHome[user.role] : '/login'} replace />
}

function App() {
  return (
    <AppProviders>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/verify-otp" element={<OtpPage />} />

          <Route element={<ProtectedRoute />}>
            <Route path="/" element={<AuthenticatedRedirect />} />

            <Route element={<ProtectedRoute roles={['SUPER_ADMIN']} />}>
              <Route element={<AppShell />}>
                <Route
                  path="/super-admin"
                  element={(
                    <Suspense fallback={<div role="status" className="min-h-64 animate-pulse rounded-xl bg-slate-200">Loading dashboard…</div>}>
                      <SuperAdminDashboard />
                    </Suspense>
                  )}
                />
                <Route path="/super-admin/vendors" element={<Suspense fallback={<div className="min-h-64 animate-pulse rounded-xl bg-slate-200" />}><VendorManagement /></Suspense>} />
                <Route path="/super-admin/orders" element={<Suspense fallback={<div className="min-h-64 animate-pulse rounded-xl bg-slate-200" />}><OrderManagement /></Suspense>} />
                <Route path="/super-admin/orders/new" element={<Suspense fallback={<div className="min-h-64 animate-pulse rounded-xl bg-slate-200" />}><CreateVendorOrder /></Suspense>} />
                <Route path="/super-admin/branches" element={<Suspense fallback={<div className="min-h-64 animate-pulse rounded-xl bg-slate-200" />}><BranchManagement /></Suspense>} />
                <Route path="/super-admin/riders" element={<Suspense fallback={<div className="min-h-64 animate-pulse rounded-xl bg-slate-200" />}><RiderManagement /></Suspense>} />
                <Route path="/super-admin/rider-performance" element={<Suspense fallback={<div className="min-h-64 animate-pulse rounded-xl bg-slate-200" />}><RiderPerformance /></Suspense>} />
                <Route path="/super-admin/dispatchers" element={<Navigate to="/super-admin/users" replace />} />
                <Route path="/super-admin/reports" element={<Suspense fallback={<div className="min-h-64 animate-pulse rounded-xl bg-slate-200" />}><ReportsAnalytics /></Suspense>} />
                <Route path="/super-admin/integrations" element={<Suspense fallback={<div className="min-h-64 animate-pulse rounded-xl bg-slate-200" />}><Integrations /></Suspense>} />
                <Route path="/super-admin/audit" element={<Suspense fallback={<div className="min-h-64 animate-pulse rounded-xl bg-slate-200" />}><AuditLogs /></Suspense>} />
                <Route path="/super-admin/settings" element={<Suspense fallback={<div className="min-h-64 animate-pulse rounded-xl bg-slate-200" />}><SuperAdminSettings /></Suspense>} />
                <Route path="/super-admin/users" element={<Suspense fallback={<div className="min-h-64 animate-pulse rounded-xl bg-slate-200" />}><UserManagement /></Suspense>} />
              </Route>
            </Route>

            <Route element={<ProtectedRoute roles={['VENDOR_ADMIN']} />}>
              <Route element={<VendorPortalShell />}>
                <Route path="/vendor" element={<Suspense fallback={<div className="min-h-64 animate-pulse rounded-xl bg-violet-100" />}><VendorDashboard /></Suspense>} />
                <Route path="/vendor/orders" element={<Suspense fallback={<div className="min-h-64 animate-pulse rounded-xl bg-violet-100" />}><VendorOrders /></Suspense>} />
                <Route path="/vendor/orders/new" element={<Suspense fallback={<div className="min-h-64 animate-pulse rounded-xl bg-violet-100" />}><CreateVendorOrder /></Suspense>} />
                <Route path="/vendor/dispatch" element={<Suspense fallback={<div className="min-h-64 animate-pulse rounded-xl bg-violet-100" />}><VendorOrders /></Suspense>} />
                <Route path="/vendor/riders" element={<Suspense fallback={<div className="min-h-64 animate-pulse rounded-xl bg-violet-100" />}><VendorRiderActivity /></Suspense>} />
                <Route path="/vendor/reports" element={<Suspense fallback={<div className="min-h-64 animate-pulse rounded-xl bg-violet-100" />}><VendorReports /></Suspense>} />
                <Route path="/vendor/history" element={<Suspense fallback={<div className="min-h-64 animate-pulse rounded-xl bg-violet-100" />}><VendorOrders /></Suspense>} />
                <Route path="/vendor/team" element={<Suspense fallback={<div className="min-h-64 animate-pulse rounded-xl bg-violet-100" />}><VendorTeam /></Suspense>} />
                <Route path="/vendor/branches" element={<Suspense fallback={<div className="min-h-64 animate-pulse rounded-xl bg-violet-100" />}><BranchManagement /></Suspense>} />
                <Route path="/vendor/profile" element={<Suspense fallback={<div className="min-h-64 animate-pulse rounded-xl bg-violet-100" />}><VendorProfile /></Suspense>} />
                <Route path="/vendor/settings" element={<Suspense fallback={<div className="min-h-64 animate-pulse rounded-xl bg-violet-100" />}><VendorConfiguration /></Suspense>} />
                <Route path="/vendor/notifications" element={<Suspense fallback={<div className="min-h-64 animate-pulse rounded-xl bg-violet-100" />}><VendorConfiguration /></Suspense>} />
              </Route>
            </Route>

            <Route element={<ProtectedRoute roles={['DISPATCHER']} />}>
              <Route element={<VendorPortalShell dispatcher />}>
                <Route path="/dispatcher" element={<Suspense fallback={<div className="min-h-64 animate-pulse rounded-xl bg-violet-100" />}><DispatcherDashboard /></Suspense>} />
                <Route path="/dispatcher/orders" element={<Suspense fallback={<div className="min-h-64 animate-pulse rounded-xl bg-violet-100" />}><VendorOrders /></Suspense>} />
                <Route path="/dispatcher/orders/:view" element={<Suspense fallback={<div className="min-h-64 animate-pulse rounded-xl bg-violet-100" />}><VendorOrders /></Suspense>} />
                <Route path="/dispatcher/create-order" element={<Suspense fallback={<div className="min-h-64 animate-pulse rounded-xl bg-violet-100" />}><CreateVendorOrder /></Suspense>} />
                <Route path="/dispatcher/notifications" element={<Suspense fallback={<div className="min-h-64 animate-pulse rounded-xl bg-violet-100" />}><PortalNotice /></Suspense>} />
                <Route path="/dispatcher/profile" element={<Suspense fallback={<div className="min-h-64 animate-pulse rounded-xl bg-violet-100" />}><PortalNotice /></Suspense>} />
              </Route>
            </Route>

            <Route element={<ProtectedRoute roles={['RIDER']} />}>
              <Route element={<AppShell />}>
                <Route path="/rider" element={<Navigate to="/rider/orders/assigned" replace />} />
                <Route path="/rider/orders/assigned" element={<ShellPlaceholder title="Assigned orders" />} />
                <Route path="/rider/orders/deliveries" element={<ShellPlaceholder title="Delivery updates" />} />
                <Route path="/rider/history" element={<ShellPlaceholder title="Completed orders — seven-day history" />} />
              </Route>
            </Route>
          </Route>

          <Route path="*" element={<AuthenticatedRedirect />} />
        </Routes>
      </BrowserRouter>
    </AppProviders>
  )
}

export default App
