import { cleanup, render, screen, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { AuthContext } from '../auth/context'
import type { AuthContextValue } from '../auth/context'
import { ProtectedRoute } from '../components/auth/ProtectedRoute'
import { apiClient } from '../lib/apiClient'
import VendorDashboard from '../pages/VendorDashboard'
import { LoginPage } from '../pages/LoginPage'

vi.mock('../lib/tenant', () => ({
  isVendorHostname: () => true,
  useVendorBranding: () => ({
    data: { id: 'vendor-1', business_name: 'Zucchini', hostname: 'zucchini.localhost', logo: null, status: 'ACTIVE', vendor_portal_enabled: true },
    isLoading: false,
    isError: false,
  }),
}))

vi.mock('../lib/apiClient', () => ({
  apiClient: { get: vi.fn(), post: vi.fn(), patch: vi.fn() },
}))

const mockedApi = vi.mocked(apiClient)
const vendorUser = {
  id: 'vendor-user',
  phone_number: '0700000001',
  email: 'admin@zucchini.test',
  first_name: 'Zuri',
  last_name: 'Admin',
  role: 'VENDOR_ADMIN' as const,
  vendor: { id: 'vendor-1', business_name: 'Zucchini' },
}
const authValue: AuthContextValue = {
  user: vendorUser,
  isLoading: false,
  otpChallenge: null,
  login: vi.fn(),
  verifyOtp: vi.fn(),
  resendOtp: vi.fn(),
  logout: vi.fn(),
}

function renderWithProviders(element: React.ReactNode, initialEntry = '/vendor') {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <AuthContext.Provider value={authValue}>
        <MemoryRouter initialEntries={[initialEntry]}>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route element={<ProtectedRoute roles={['VENDOR_ADMIN']} />}>
              <Route path="/vendor" element={element} />
            </Route>
            <Route path="/super-admin" element={<div>Super Admin Portal</div>} />
          </Routes>
        </MemoryRouter>
      </AuthContext.Provider>
    </QueryClientProvider>,
  )
}

beforeEach(() => {
  mockedApi.get.mockReset()
  mockedApi.post.mockReset()
})
afterEach(cleanup)

describe('vendor portal', () => {
  it('loads real vendor summary values and order records', async () => {
    mockedApi.get.mockResolvedValue({ data: {
      vendor: { id: 'vendor-1', business_name: 'Zucchini', status: 'ACTIVE' },
      total_orders: 3,
      pending_dispatch: 1,
      out_for_delivery: 1,
      delivered: 1,
      failed: 0,
      success_rate: 100,
      source_breakdown: [{ source: 'MANUAL', count: 3 }],
      daily_performance: [{ date: '2026-11-24', total_orders: 3, delivered_orders: 1, failed_orders: 0 }],
      delivery_progress: { dispatched: 1, on_the_way: 1, pending: 0 },
      active_riders: [{ id: 'rider-1', name: 'Rider One', status: 'ACTIVE', assigned_orders: 1 }],
      recent_orders: [{
        id: 'order-1', order_number: 'EBX-TEST1', external_order_id: '', customer_name: 'Test Customer',
        delivery_area: 'Nairobi', total_amount: '1000.00', status: 'DELIVERED', rider_name: 'Rider One',
        created_at: '2026-11-24T10:00:00Z',
      }],
    } })
    renderWithProviders(<VendorDashboard />)

    expect(await screen.findByText('Welcome back, Zuri!')).toBeInTheDocument()
    expect(screen.getByText(/Here’s what’s happening with Zucchini/)).toBeInTheDocument()
    await waitFor(() => expect(screen.getByText('EBX-TEST1')).toBeInTheDocument())
    expect(screen.getByText('KSh 1,000')).toBeInTheDocument()
  })

  it('retries failed dashboard requests', async () => {
    mockedApi.get.mockRejectedValueOnce(new Error('Unavailable')).mockResolvedValueOnce({ data: {
      vendor: { id: 'vendor-1', business_name: 'Zucchini', status: 'ACTIVE' },
      total_orders: 0, pending_dispatch: 0, out_for_delivery: 0, delivered: 0, failed: 0,
      success_rate: null, source_breakdown: [], daily_performance: [],
      delivery_progress: { dispatched: 0, on_the_way: 0, pending: 0 }, active_riders: [], recent_orders: [],
    } })
    renderWithProviders(<VendorDashboard />)

    expect(await screen.findByText('Unavailable')).toBeInTheDocument()
    mockedApi.get.mockClear()
    mockedApi.get.mockResolvedValue({ data: {
      vendor: { id: 'vendor-1', business_name: 'Zucchini', status: 'ACTIVE' },
      total_orders: 0, pending_dispatch: 0, out_for_delivery: 0, delivered: 0, failed: 0,
      success_rate: null, source_breakdown: [], daily_performance: [],
      delivery_progress: { dispatched: 0, on_the_way: 0, pending: 0 }, active_riders: [], recent_orders: [],
    } })
    screen.getByRole('button', { name: 'Retry' }).click()
    await waitFor(() => expect(mockedApi.get).toHaveBeenCalledWith('/orders/vendor-summary/', { params: {} }))
  })

  it('preserves Super Admin redirection through role-based protection', async () => {
    render(
      <AuthContext.Provider value={{ ...authValue, user: { ...vendorUser, role: 'SUPER_ADMIN' } }}>
        <MemoryRouter initialEntries={['/vendor']}>
          <Routes>
            <Route element={<ProtectedRoute roles={['VENDOR_ADMIN']} />}>
              <Route path="/vendor" element={<div>Vendor dashboard</div>} />
            </Route>
            <Route path="/super-admin" element={<div>Super Admin Portal</div>} />
          </Routes>
        </MemoryRouter>
      </AuthContext.Provider>,
    )
    expect(await screen.findByText('Super Admin Portal')).toBeInTheDocument()
  })

  it('shows vendor branding on registered vendor hostnames', async () => {
    render(
      <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
        <AuthContext.Provider value={{ ...authValue, user: null }}>
          <MemoryRouter initialEntries={['/login']}>
            <LoginPage />
          </MemoryRouter>
        </AuthContext.Provider>
      </QueryClientProvider>,
    )

    expect(await screen.findByRole('heading', { name: 'Sign in to Zucchini' })).toBeInTheDocument()
  })
})
