import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { QueryClient, QueryClientProvider, useQuery, useQueryClient } from '@tanstack/react-query'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { AuthContext } from '../auth/context'
import type { AuthContextValue } from '../auth/context'
import { useBranchSelection } from '../auth/BranchContext'
import { VendorPortalShell } from '../components/layout/VendorPortalShell'
import { apiClient } from '../lib/apiClient'
import BranchManagement from '../pages/BranchManagement'
import { BRANCH_ACCESS_REVOKED_EVENT } from '../lib/queryClient'
import { createAppQueryClient } from '../lib/queryClient'

vi.mock('../lib/tenant', () => ({
  useVendorBranding: () => ({ data: { id: 'vendor-1', business_name: 'Zucchini', status: 'ACTIVE', logo: null } }),
}))

vi.mock('../lib/apiClient', () => ({
  apiClient: { get: vi.fn(), post: vi.fn(), patch: vi.fn(), delete: vi.fn() },
}))

const api = vi.mocked(apiClient)
const vendorUser = {
  id: 'vendor-admin', phone_number: '0700000001', email: 'admin@zucchini.test',
  first_name: 'Vendor', last_name: 'Admin', role: 'VENDOR_ADMIN' as const,
  vendor: { id: 'vendor-1', business_name: 'Zucchini' },
}
const dispatcherUser = { ...vendorUser, id: 'dispatcher', role: 'DISPATCHER' as const }
const authValue: AuthContextValue = {
  user: vendorUser, isLoading: false, otpChallenge: null,
  login: vi.fn(), verifyOtp: vi.fn(), resendOtp: vi.fn(), logout: vi.fn(),
}
const branchOne = { id: 'branch-1', vendor: 'vendor-1', name: 'Westlands', code: 'WEST', physical_location: 'Westlands, Nairobi', status: 'ACTIVE' as const, active_dispatcher_count: 1 }
const branchTwo = { id: 'branch-2', vendor: 'vendor-1', name: 'CBD', code: 'CBD', physical_location: 'CBD, Nairobi', status: 'ACTIVE' as const, active_dispatcher_count: 1 }
const dispatcher = { id: 'dispatcher-1', first_name: 'Dana', last_name: 'Dispatch', phone_number: '0711000000', is_active: true, role: 'DISPATCHER', vendor: 'vendor-1' }

function renderWith(element: React.ReactNode, user: AuthContextValue['user'] = vendorUser, path = '/vendor/branches') {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false, refetchOnWindowFocus: false } } })
  const result = render(
    <QueryClientProvider client={client}>
      <AuthContext.Provider value={{ ...authValue, user }}>
        <MemoryRouter initialEntries={[path]}>{element}</MemoryRouter>
      </AuthContext.Provider>
    </QueryClientProvider>,
  )
  return { ...result, client }
}

beforeEach(() => {
  localStorage.clear()
  api.get.mockReset()
  api.post.mockReset()
  api.patch.mockReset()
  api.delete.mockReset()
})
afterEach(cleanup)

describe('branch management and dispatcher branch selection', () => {
  it('shows vendor branches, staffing counts and assigned Dispatchers', async () => {
    api.get.mockImplementation(async (url) => {
      if (url === '/vendors/configuration/branches/') return { data: [branchOne] } as never
      if (url === '/auth/users/') return { data: [dispatcher] } as never
      if (url.includes('/dispatchers/')) return { data: [{ id: 12, dispatcher: dispatcher.id, dispatcher_name: 'Dana Dispatch', dispatcher_phone: dispatcher.phone_number, dispatcher_is_active: true, is_active: true }] } as never
      return { data: [] } as never
    })
    renderWith(<BranchManagement />)
    expect(await screen.findByRole('heading', { name: 'Branch management' })).toBeInTheDocument()
    expect(await screen.findByText('Westlands')).toBeInTheDocument()
    expect(screen.getByText('1 assigned')).toBeInTheDocument()
    expect(await screen.findByText('Dana Dispatch')).toBeInTheDocument()
  })

  it('creates an active branch with selected Dispatcher assignments', async () => {
    api.get.mockImplementation(async (url) => {
      if (url === '/vendors/configuration/branches/') return { data: [] } as never
      if (url === '/auth/users/') return { data: [dispatcher] } as never
      return { data: [] } as never
    })
    api.post.mockResolvedValue({ data: branchOne } as never)
    renderWith(<BranchManagement />)
    fireEvent.click(await screen.findByRole('button', { name: /create branch/i }))
    fireEvent.change(screen.getByLabelText('Branch name'), { target: { value: 'Westlands' } })
    fireEvent.change(screen.getByLabelText('Branch code'), { target: { value: 'WEST' } })
    fireEvent.change(screen.getByLabelText('Physical address'), { target: { value: 'Westlands, Nairobi' } })
    await userEvent.selectOptions(screen.getByRole('listbox'), dispatcher.id)
    fireEvent.click(screen.getByRole('button', { name: 'Save branch' }))
    await waitFor(() => expect(api.post).toHaveBeenCalledWith('/vendors/configuration/branches/', expect.objectContaining({
      name: 'Westlands', code: 'WEST', status: 'ACTIVE', initial_dispatcher_ids: [dispatcher.id],
    }), { params: {} }))
  })

  it('switches branches and refetches branch-scoped order data', async () => {
    api.get.mockImplementation(async (url, config) => {
      if (url === '/vendors/assigned-branches/') return { data: [branchOne, branchTwo] } as never
      if (url === '/orders/') return { data: [{ branch_id: (config?.params as { branch_id?: string } | undefined)?.branch_id ?? '' }] } as never
      return { data: [] } as never
    })
    function BranchBoundProbe() {
      const { selectedBranchId } = useBranchSelection()
      const result = useQuery({
        queryKey: ['probe-orders', selectedBranchId],
        queryFn: async () => (await apiClient.get('/orders/', { params: selectedBranchId ? { branch_id: selectedBranchId } : {} })).data,
        enabled: Boolean(selectedBranchId),
      })
      return <output>{(result.data as Array<{ branch_id: string }> | undefined)?.[0]?.branch_id ?? ''}</output>
    }
    renderWith(
      <Routes><Route path="/dispatcher" element={<VendorPortalShell dispatcher />}><Route index element={<BranchBoundProbe />} /></Route></Routes>,
      dispatcherUser,
      '/dispatcher',
    )
    const selector = await screen.findByRole('combobox', { name: 'Select branch' })
    await waitFor(() => expect(screen.getByText(branchOne.id)).toBeInTheDocument())
    fireEvent.change(selector, { target: { value: branchTwo.id } })
    await waitFor(() => expect(screen.getByText(branchTwo.id)).toBeInTheDocument())
    expect(api.get).toHaveBeenCalledWith('/orders/', { params: { branch_id: branchTwo.id } })
  })

  it('clears cached branch data and removes a revoked branch from the selector', async () => {
    let assignmentChecks = 0
    api.get.mockImplementation(async (url) => {
      if (url === '/vendors/assigned-branches/') {
        assignmentChecks += 1
        return { data: assignmentChecks === 1 ? [branchOne, branchTwo] : [branchTwo] } as never
      }
      return { data: [] } as never
    })
    function BranchBoundProbe() {
      const { selectedBranchId } = useBranchSelection()
      return <output>{selectedBranchId}</output>
    }
    const { client } = renderWith(
      <Routes><Route path="/dispatcher" element={<VendorPortalShell dispatcher />}><Route index element={<BranchBoundProbe />} /></Route></Routes>,
      dispatcherUser,
      '/dispatcher',
    )
    await screen.findByRole('option', { name: 'Westlands' })
    client.setQueryData(['vendor-orders', 'dispatcher', branchOne.id], [{ id: 'order-1', customer_name: 'Private order' }])
    client.setQueryData(['vendor-summary', 'dispatcher', branchOne.id], { total_orders: 1 })

    window.dispatchEvent(new CustomEvent(BRANCH_ACCESS_REVOKED_EVENT, { detail: { branchId: branchOne.id } }))

    await waitFor(() => expect(client.getQueryData(['vendor-orders', 'dispatcher', branchOne.id])).toBeUndefined())
    await waitFor(() => expect(screen.queryByRole('option', { name: 'Westlands' })).not.toBeInTheDocument())
    expect(client.getQueryData(['vendor-summary', 'dispatcher', branchOne.id])).toBeUndefined()
    expect(await screen.findByRole('alert')).toHaveTextContent('Branch access changed')
  })

  it('clears cached branch data when a refresh reports the branch suspended', async () => {
    let assignmentChecks = 0
    api.get.mockImplementation(async (url) => {
      if (url === '/vendors/assigned-branches/') {
        assignmentChecks += 1
        return { data: assignmentChecks === 1 ? [branchOne] : [{ ...branchOne, status: 'INACTIVE' }] } as never
      }
      return { data: [] } as never
    })
    function RefreshProbe() {
      const client = useQueryClient()
      const { selectedBranchId } = useBranchSelection()
      return <><output>{selectedBranchId}</output><button onClick={() => void client.invalidateQueries({ queryKey: ['available-branches'] })}>Refresh branches</button></>
    }
    const { client } = renderWith(
      <Routes><Route path="/dispatcher" element={<VendorPortalShell dispatcher />}><Route index element={<RefreshProbe />} /></Route></Routes>,
      dispatcherUser,
      '/dispatcher',
    )
    await screen.findByRole('option', { name: 'Westlands' })
    client.setQueryData(['vendor-summary', 'dispatcher', branchOne.id], { total_orders: 2 })

    fireEvent.click(screen.getByRole('button', { name: 'Refresh branches' }))

    await waitFor(() => expect(screen.queryByRole('option', { name: 'Westlands' })).not.toBeInTheDocument())
    expect(client.getQueryData(['vendor-summary', 'dispatcher', branchOne.id])).toBeUndefined()
  })

  it('turns branch-scoped 403 responses into revocation events', async () => {
    const client = createAppQueryClient()
    const eventHandler = vi.fn()
    window.addEventListener(BRANCH_ACCESS_REVOKED_EVENT, eventHandler)
    try {
      await expect(client.fetchQuery({
        queryKey: ['branch-data', branchOne.id],
        meta: { branchId: branchOne.id },
        retry: false,
        queryFn: async () => { throw { response: { status: 403 } } },
      })).rejects.toBeDefined()
      expect(eventHandler).toHaveBeenCalledOnce()
      expect(eventHandler.mock.calls[0][0]).toMatchObject({ detail: { branchId: branchOne.id } })
    } finally {
      window.removeEventListener(BRANCH_ACCESS_REVOKED_EVENT, eventHandler)
      client.clear()
    }
  })
})
