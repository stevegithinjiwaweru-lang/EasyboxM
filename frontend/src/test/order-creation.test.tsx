import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { AuthContext } from '../auth/context'
import type { AuthContextValue } from '../auth/context'
import { BranchContext, type AssignedBranch } from '../auth/BranchContext'
import { apiClient } from '../lib/apiClient'
import CreateVendorOrder from '../pages/CreateVendorOrder'

vi.mock('../lib/apiClient', () => ({ apiClient: { get: vi.fn(), post: vi.fn() } }))
const api = vi.mocked(apiClient)

const vendorAdmin = {
  id: 'admin', phone_number: '0700000001', email: 'admin@example.test', first_name: 'Vendor', last_name: 'Admin',
  role: 'VENDOR_ADMIN' as const, vendor: { id: 'vendor-1', business_name: 'Vendor One' },
}
const superAdmin = { ...vendorAdmin, id: 'super', role: 'SUPER_ADMIN' as const, vendor: null }
const dispatcher = { ...vendorAdmin, id: 'dispatcher', role: 'DISPATCHER' as const }
const branchOne: AssignedBranch = {
  id: 'branch-1', name: 'Central', code: 'CTR', physical_location: 'Nairobi', status: 'ACTIVE', active_dispatcher_count: 1,
}
const branchTwo: AssignedBranch = {
  id: 'branch-2', name: 'West', code: 'WST', physical_location: 'Nairobi', status: 'ACTIVE', active_dispatcher_count: 1,
}
const auth: AuthContextValue = {
  user: vendorAdmin, isLoading: false, otpChallenge: null,
  login: vi.fn(), verifyOtp: vi.fn(), resendOtp: vi.fn(), logout: vi.fn(),
}

function renderPage(user: AuthContextValue['user'], branches: AssignedBranch[] = [], refreshBranches = vi.fn(async () => undefined)) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <AuthContext.Provider value={{ ...auth, user }}>
        <BranchContext.Provider value={{
          branches, selectedBranchId: branches[0]?.id ?? '', setSelectedBranchId: vi.fn(async () => undefined),
          isLoading: false, refreshBranches,
        }}>
          <MemoryRouter><CreateVendorOrder /></MemoryRouter>
        </BranchContext.Provider>
      </AuthContext.Provider>
    </QueryClientProvider>,
  )
}

function fillOrder() {
  fireEvent.change(screen.getByLabelText('Customer name'), { target: { value: 'Customer' } })
  fireEvent.change(screen.getByLabelText('Phone number'), { target: { value: '0712345678' } })
  fireEvent.change(screen.getByLabelText('Delivery address'), { target: { value: '1 Main Street' } })
  fireEvent.change(screen.getByLabelText('Delivery area'), { target: { value: 'Nairobi' } })
  fireEvent.change(screen.getByLabelText('Customer payment (KSh)'), { target: { value: '1000' } })
}

beforeEach(() => { api.get.mockReset(); api.post.mockReset() })
afterEach(cleanup)

describe('role-scoped order creation', () => {
  it('lets a Vendor Admin select an own-vendor active branch and submits it', async () => {
    api.get.mockResolvedValue({ data: [branchOne, branchTwo] } as never)
    api.post.mockResolvedValue({ data: { order_number: 'EBX-123' } } as never)
    renderPage(vendorAdmin)
    await screen.findByRole('option', { name: /Central/ })
    fireEvent.change(screen.getByLabelText('Order branch'), { target: { value: branchTwo.id } })
    fillOrder()
    fireEvent.click(screen.getByRole('button', { name: 'Create order' }))
    await waitFor(() => expect(api.post).toHaveBeenCalledWith('/orders/', expect.objectContaining({
      vendor: vendorAdmin.vendor.id, branch: branchTwo.id, source: 'MANUAL',
    })))
    expect(api.get).toHaveBeenCalledWith('/vendors/configuration/branches/', { params: {} })
  })

  it('lets a Super Admin choose a vendor and only that vendor’s branch list', async () => {
    api.get.mockImplementation(async (url) => {
      if (url === '/vendors/') return { data: [{ id: 'vendor-2', business_name: 'Vendor Two', status: 'ACTIVE' }] } as never
      if (url === '/vendors/configuration/branches/') return { data: [branchTwo] } as never
      return { data: [] } as never
    })
    api.post.mockResolvedValue({ data: { order_number: 'EBX-456' } } as never)
    renderPage(superAdmin)
    await screen.findByRole('option', { name: 'Vendor Two' })
    await userEvent.selectOptions(screen.getByLabelText('Order vendor'), 'vendor-2')
    expect(screen.getByLabelText('Order vendor')).toHaveValue('vendor-2')
    await waitFor(() => expect(api.get).toHaveBeenCalledWith('/vendors/configuration/branches/', { params: { vendor_id: 'vendor-2' } }))
    await screen.findByRole('option', { name: /West/ })
    fillOrder()
    fireEvent.click(screen.getByRole('button', { name: 'Create order' }))
    await waitFor(() => expect(api.post).toHaveBeenCalledWith('/orders/', expect.objectContaining({
      vendor: 'vendor-2', branch: branchTwo.id,
    })))
    expect(api.get).toHaveBeenCalledWith('/vendors/configuration/branches/', { params: { vendor_id: 'vendor-2' } })
  })

  it('refreshes assignments and shows a clear message when Dispatcher branch access is revoked', async () => {
    const refreshBranches = vi.fn(async () => undefined)
    api.post.mockRejectedValue({ isAxiosError: true, response: { status: 400, data: { branch: ['Not assigned'] } } })
    renderPage(dispatcher, [branchOne], refreshBranches)
    fillOrder()
    fireEvent.click(screen.getByRole('button', { name: 'Create order' }))
    expect(await screen.findByText(/Branch access changed/)).toBeInTheDocument()
    expect(refreshBranches).toHaveBeenCalled()
    expect(api.post).toHaveBeenCalledWith('/orders/', expect.objectContaining({ branch: branchOne.id }))
  })
})
