import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import VendorTeam from '../pages/VendorTeam'
import { AuthContext } from '../auth/context'
import type { AuthContextValue } from '../auth/context'
import { apiClient } from '../lib/apiClient'

vi.mock('../lib/apiClient', () => ({ apiClient: { get: vi.fn(), post: vi.fn(), patch: vi.fn() } }))
const api = vi.mocked(apiClient)
const authValue: AuthContextValue = {
  user: { id: 'vendor-admin', phone_number: '0700000001', email: 'admin@example.test', first_name: 'Vendor', last_name: 'Admin', role: 'VENDOR_ADMIN', vendor: { id: 'vendor-1', business_name: 'Vendor One' } },
  isLoading: false, otpChallenge: null, login: vi.fn(), verifyOtp: vi.fn(), resendOtp: vi.fn(), logout: vi.fn(),
}

function renderPage() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(<QueryClientProvider client={client}><AuthContext.Provider value={authValue}><VendorTeam /></AuthContext.Provider></QueryClientProvider>)
}

beforeEach(() => { api.get.mockReset(); api.post.mockReset(); api.patch.mockReset() })
afterEach(cleanup)

describe('Vendor Admin team management', () => {
  it('offers only vendor-level roles and creates a Vendor Admin without vendor reassignment controls', async () => {
    api.get.mockResolvedValue({ data: [] } as never)
    api.post.mockResolvedValue({ data: { id: 'created-user' } } as never)
    renderPage()

    fireEvent.click(await screen.findByRole('button', { name: 'Create vendor user' }))
    fireEvent.change(screen.getByLabelText('Role'), { target: { value: 'VENDOR_ADMIN' } })
    expect(screen.getByRole('option', { name: 'Dispatcher' })).toBeInTheDocument()
    expect(screen.getByRole('option', { name: 'Vendor Admin' })).toBeInTheDocument()
    expect(screen.queryByRole('option', { name: 'Super Admin' })).not.toBeInTheDocument()
    fireEvent.change(screen.getByLabelText('First name'), { target: { value: 'Alex' } })
    fireEvent.change(screen.getByLabelText('Last name'), { target: { value: 'Admin' } })
    fireEvent.change(screen.getByLabelText('Phone number'), { target: { value: '0700000999' } })
    fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'alex-admin@example.test' } })
    fireEvent.change(screen.getByLabelText('Temporary password'), { target: { value: 'StrongTestPassword!123' } })
    fireEvent.click(screen.getByRole('button', { name: 'Save user' }))

    await waitFor(() => expect(api.post).toHaveBeenCalledWith('/auth/users/', expect.objectContaining({
      first_name: 'Alex', last_name: 'Admin', phone_number: '0700000999', email: 'alex-admin@example.test',
      role: 'VENDOR_ADMIN', password: 'StrongTestPassword!123',
    })))
    expect(api.post.mock.calls[0][1]).not.toHaveProperty('vendor')
  })

  it('submits a permitted Dispatcher to Vendor Admin role change', async () => {
    api.get.mockResolvedValue({ data: [{
      id: 'dispatcher-1', first_name: 'Drew', last_name: 'Dispatcher', phone_number: '0700000111',
      email: null, role: 'DISPATCHER', is_active: true,
    }] } as never)
    api.patch.mockResolvedValue({ data: { id: 'dispatcher-1' } } as never)
    renderPage()

    fireEvent.click(await screen.findByRole('button', { name: 'Edit' }))
    fireEvent.change(screen.getByLabelText('Role'), { target: { value: 'VENDOR_ADMIN' } })
    fireEvent.click(screen.getByRole('button', { name: 'Save user' }))

    await waitFor(() => expect(api.patch).toHaveBeenCalledWith('/auth/users/dispatcher-1/', expect.objectContaining({
      role: 'VENDOR_ADMIN',
    })))
  })
})
