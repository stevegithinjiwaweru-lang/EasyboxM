import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import SuperAdminDashboard from '../pages/SuperAdminDashboard'
import { apiClient } from '../lib/apiClient'
import { AuthContext } from '../auth/context'

vi.mock('../lib/apiClient', () => ({
  apiClient: {
    get: vi.fn(),
    post: vi.fn(),
  },
}))

const mockedApi = vi.mocked(apiClient)

const summary = {
  total_orders: 120,
  pending_orders: 10,
  pending_dispatch_orders: 25,
  processing_orders: 15,
  dispatched_orders: 20,
  delivered_orders: 65,
  failed_orders: 7,
  cancelled_orders: 3,
  total_vendors: 12,
  active_vendors: 8,
  pending_vendors: 3,
  suspended_vendors: 1,
  total_riders: 24,
  active_riders: 18,
  inactive_riders: 6,
  vendor_performance: [
    {
      vendor_id: 'vendor-1',
      vendor_name: 'Naivas',
      total_orders: 30,
      delivered_orders: 27,
      failed_orders: 3,
      success_rate: 90,
    },
  ],
  daily_performance: [
    {
      date: '2026-11-18',
      delivered_orders: 8,
      failed_orders: 1,
      total_deliveries: 9,
      success_rate: 88.9,
    },
  ],
  rider_performance: [
    {
      rider_id: 'rider-1',
      rider_name: 'Sam Rider',
      is_active: false,
      assigned_orders: 1,
      completed_deliveries: 12,
      current_delivery_progress: {
        order_number: 'EBX-123',
        status: 'IN_TRANSIT',
        status_label: 'In Transit',
      },
      vendor_activity: [
        { vendor_id: 'vendor-1', vendor_name: 'Naivas', assigned_orders: 1 },
      ],
    },
  ],
  operations_health: {
    unassigned_ready_orders: 2,
    in_progress_deliveries: 4,
    status: 'attention',
  },
}

const emptySummary = {
  total_orders: 0,
  pending_orders: 0,
  pending_dispatch_orders: 0,
  processing_orders: 0,
  dispatched_orders: 0,
  delivered_orders: 0,
  failed_orders: 0,
  cancelled_orders: 0,
  total_vendors: 0,
  active_vendors: 0,
  pending_vendors: 0,
  suspended_vendors: 0,
  total_riders: 0,
  active_riders: 0,
  inactive_riders: 0,
  vendor_performance: [],
  daily_performance: [],
  rider_performance: [],
  operations_health: {
    unassigned_ready_orders: 0,
    in_progress_deliveries: 0,
    status: 'operational',
  },
}

function renderDashboard() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })
  const testUser = {
    id: 'admin-1',
    phone_number: '0700000000',
    email: 'admin@example.test',
    first_name: 'Ada',
    last_name: 'Admin',
    role: 'SUPER_ADMIN' as const,
  }

  return render(
    <QueryClientProvider client={queryClient}>
      <AuthContext.Provider
        value={{
          user: testUser,
          isLoading: false,
          otpChallenge: null,
          login: async () => ({ kind: 'authenticated', user: testUser }),
          verifyOtp: async () => testUser,
          resendOtp: async () => '',
          logout: async () => {},
        }}
      >
        <SuperAdminDashboard />
      </AuthContext.Provider>
    </QueryClientProvider>,
  )
}

beforeEach(() => {
  mockedApi.get.mockReset()
})

afterEach(cleanup)

describe('Super Admin dashboard', () => {
  it('loads the management summary and renders the aggregate statistics', async () => {
    mockedApi.get.mockResolvedValue({ data: summary })

    renderDashboard()

    expect(await screen.findByText('Welcome back, Ada')).toBeInTheDocument()
    expect(await screen.findByText('120', { selector: 'p' })).toBeInTheDocument()
    expect(screen.getByText('65')).toBeInTheDocument()
    expect(screen.getAllByText('Naivas')).toHaveLength(2)
    expect(screen.getByText('Sam Rider')).toBeInTheDocument()
    expect(screen.getByText('Deactivated')).toBeInTheDocument()
    expect(screen.getByText('Attention required')).toBeInTheDocument()
    expect(mockedApi.get).toHaveBeenCalledWith('/orders/management-summary/')
  })

  it('shows an empty state when the summary contains no records', async () => {
    mockedApi.get.mockResolvedValue({ data: emptySummary })

    renderDashboard()

    expect(await screen.findByText(/No operational records yet/)).toBeInTheDocument()
    expect(screen.getByText('No orders to show for the selected metrics.')).toBeInTheDocument()
    expect(screen.getByText('No registered vendors have orders in the selected range.')).toBeInTheDocument()
  })

  it('shows the request error and allows retrying', async () => {
    mockedApi.get
      .mockRejectedValueOnce(new Error('Network unavailable'))
      .mockResolvedValueOnce({ data: summary })

    renderDashboard()

    expect(await screen.findByText('Network unavailable')).toBeInTheDocument()
    mockedApi.get.mockClear()
    mockedApi.get.mockResolvedValue({ data: summary })
    screen.getByRole('button', { name: 'Try again' }).click()

    await waitFor(() => expect(mockedApi.get).toHaveBeenCalledWith('/orders/management-summary/'))
    expect(await screen.findByText('Attention required')).toBeInTheDocument()
  })

  it('filters the summary by the selected date range', async () => {
    mockedApi.get.mockResolvedValue({ data: summary })

    renderDashboard()

    await screen.findByText('Welcome back, Ada')
    fireEvent.change(screen.getByLabelText('Start date'), { target: { value: '2026-11-01' } })

    await waitFor(() => {
      expect(mockedApi.get).toHaveBeenLastCalledWith('/orders/management-summary/', {
        params: { start_date: '2026-11-01' },
      })
    })
  })
})
