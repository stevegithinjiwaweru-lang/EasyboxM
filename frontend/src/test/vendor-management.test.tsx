import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import VendorManagement from '../pages/VendorManagement'
import { apiClient } from '../lib/apiClient'

vi.mock('../lib/apiClient', () => ({
  apiClient: { get: vi.fn(), post: vi.fn(), patch: vi.fn() },
}))

const api = vi.mocked(apiClient)
const vendor = {
  id: 'vendor-1', business_name: 'Test Vendor', hostname: null, logo: null,
  contact_person: 'Taylor', phone_number: '0700000000', email: '',
  physical_address: '', operating_areas: '', status: 'PENDING', vendor_admin: null,
  operational_settings: {
    order_source: 'CSV', order_management: 'HYBRID', rider_management: 'BOTH',
    dispatch_management: 'VENDOR', delivery_updates: 'API', payment_methods: ['MPESA'],
    otp_authentication_enabled: false, vendor_portal_enabled: false,
  },
}

function renderPage() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(<QueryClientProvider client={client}><VendorManagement /></QueryClientProvider>)
}

beforeEach(() => {
  api.get.mockReset()
  api.post.mockReset()
  api.patch.mockReset()
})
afterEach(cleanup)

describe('Super Admin vendor configuration', () => {
  it('shows persisted settings when reopening a vendor and submits updates with that vendor', async () => {
    api.get.mockResolvedValue({ data: [vendor] })
    api.patch.mockResolvedValue({ data: vendor })
    renderPage()

    fireEvent.click(await screen.findByRole('button', { name: 'Edit' }))
    expect(screen.getByLabelText('Order source')).toHaveValue('CSV')
    expect(screen.getByLabelText('Order management')).toHaveValue('HYBRID')
    expect(screen.getByLabelText('Vendor portal enabled')).not.toBeChecked()
    fireEvent.change(screen.getByLabelText('Order source'), { target: { value: 'API' } })
    fireEvent.click(screen.getByRole('button', { name: 'Save vendor' }))

    await waitFor(() => expect(api.patch).toHaveBeenCalledWith(
      '/vendors/vendor-1/', expect.any(FormData), { headers: { 'Content-Type': 'multipart/form-data' } },
    ))
    const formData = api.patch.mock.calls[0][1] as FormData
    expect(JSON.parse(formData.get('operational_settings') as string).order_source).toBe('API')
  })

  it('starts new vendor registration with the standard configuration defaults', async () => {
    api.get.mockResolvedValue({ data: [] })
    renderPage()
    fireEvent.click(await screen.findByRole('button', { name: /Add vendor/i }))
    expect(screen.getByLabelText('Order source')).toHaveValue('MANUAL')
    expect(screen.getByLabelText('Order management')).toHaveValue('EASYBOX')
    expect(screen.getByLabelText('Vendor portal enabled')).toBeChecked()
    expect(screen.getByLabelText('COD')).toBeChecked()
    expect(screen.getByLabelText('M-Pesa')).toBeChecked()
    expect(screen.getByRole('heading', { name: 'Vendor Administrator Account' })).toBeInTheDocument()
    expect(screen.getByLabelText('Initial password')).toBeRequired()
    expect(screen.getByLabelText('Confirm password')).toBeRequired()
  })

  it('submits the new vendor and administrator together and validates password confirmation', async () => {
    api.get.mockResolvedValue({ data: [] })
    api.post.mockResolvedValue({ data: { id: 'new-vendor' } })
    renderPage()
    fireEvent.click(await screen.findByRole('button', { name: /Add vendor/i }))

    fireEvent.change(screen.getByLabelText('Business name'), { target: { value: 'Ovanzi' } })
    fireEvent.change(screen.getByLabelText('Contact person'), { target: { value: 'Business Contact' } })
    fireEvent.change(screen.getAllByLabelText('Phone number')[0], { target: { value: '0700000100' } })
    fireEvent.change(screen.getByLabelText('Full name'), { target: { value: 'Ovanzi Admin' } })
    fireEvent.change(screen.getByLabelText('Email address'), { target: { value: 'admin@ovanzi.test' } })
    fireEvent.change(screen.getAllByLabelText('Phone number')[1], { target: { value: '0700000101' } })
    fireEvent.change(screen.getByLabelText('Initial password'), { target: { value: 'StrongTestPassword!123' } })
    fireEvent.change(screen.getByLabelText('Confirm password', { exact: false }), { target: { value: 'DifferentPassword!123' } })
    expect(screen.getByRole('alert')).toHaveTextContent('Passwords do not match.')
    expect(screen.getByRole('button', { name: 'Save vendor' })).toBeDisabled()

    fireEvent.change(screen.getByLabelText('Confirm password', { exact: false }), { target: { value: 'StrongTestPassword!123' } })
    fireEvent.click(screen.getByRole('button', { name: 'Save vendor' }))
    await waitFor(() => expect(api.post).toHaveBeenCalledWith(
      '/vendors/', expect.any(FormData), { headers: { 'Content-Type': 'multipart/form-data' } },
    ))
    const submitted = api.post.mock.calls[0][1] as FormData
    expect(JSON.parse(submitted.get('vendor_admin_account') as string)).toMatchObject({
      full_name: 'Ovanzi Admin',
      email: 'admin@ovanzi.test',
      phone_number: '0700000101',
      password: 'StrongTestPassword!123',
      confirm_password: 'StrongTestPassword!123',
    })
  })
})
