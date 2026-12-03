import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { isAxiosError } from 'axios'
import { Building2, Eye, EyeOff, Plus, Search } from 'lucide-react'
import { apiClient } from '../lib/apiClient'
import type { ApiErrorResponse } from '../types/api'
import { Card } from '../components/ui/Card'
import { Button } from '../components/ui/Button'
import { Modal } from '../components/ui/Modal'
import { Toast } from '../components/ui/Toast'
import { EmptyPanel, ErrorPanel, LoadingPanel } from '../components/ui/StatePanel'
import { Pagination } from '../components/ui/Pagination'

type VendorSettings = {
  order_source: string
  order_management: string
  rider_management: string
  dispatch_management: string
  delivery_updates: string
  payment_methods: string[]
  otp_authentication_enabled: boolean
  vendor_portal_enabled: boolean
}

type VendorAdminAccount = {
  full_name: string
  email: string
  phone_number: string
  password: string
  confirm_password: string
}

type Vendor = {
  id: string
  business_name: string
  hostname: string | null
  logo: string | null
  contact_person: string
  phone_number: string
  email: string
  physical_address: string
  operating_areas: string
  status: string
  vendor_admin: string | null
  operational_settings: VendorSettings
}

const statuses = ['PENDING', 'ACTIVE', 'SUSPENDED', 'INACTIVE', 'ARCHIVED']
const blankVendor = {
  business_name: '', hostname: '', contact_person: '', phone_number: '', email: '',
  physical_address: '', operating_areas: '', status: 'PENDING', vendor_admin: '',
}
const defaultSettings: VendorSettings = {
  order_source: 'MANUAL',
  order_management: 'EASYBOX',
  rider_management: 'EASYBOX',
  dispatch_management: 'EASYBOX',
  delivery_updates: 'RIDER_APP',
  payment_methods: ['COD', 'MPESA'],
  otp_authentication_enabled: true,
  vendor_portal_enabled: true,
}
const blankAdmin: VendorAdminAccount = {
  full_name: '', email: '', phone_number: '', password: '', confirm_password: '',
}
const settingOptions: Record<Exclude<keyof VendorSettings, 'payment_methods' | 'otp_authentication_enabled' | 'vendor_portal_enabled'>, string[]> = {
  order_source: ['MANUAL', 'SHOPIFY', 'CSV', 'API'],
  order_management: ['EXTERNAL', 'EASYBOX', 'HYBRID'],
  rider_management: ['EASYBOX', 'VENDOR', 'BOTH'],
  dispatch_management: ['VENDOR', 'EASYBOX'],
  delivery_updates: ['RIDER_APP', 'CSV', 'API'],
}

function errorMessage(error: unknown) {
  if (isAxiosError<ApiErrorResponse>(error)) {
    const data = error.response?.data
    const detail = data?.detail ?? data?.message
    if (typeof detail === 'string') return detail
    for (const value of Object.values(data ?? {})) {
      if (typeof value === 'string') return value
      if (Array.isArray(value) && typeof value[0] === 'string') return value[0]
      if (typeof value === 'object' && value !== null) {
        const nested = Object.values(value).flat().find((item) => typeof item === 'string')
        if (typeof nested === 'string') return nested
      }
    }
  }
  return error instanceof Error ? error.message : 'Unable to complete the request.'
}

export default function VendorManagement() {
  const queryClient = useQueryClient()
  const [search, setSearch] = useState('')
  const [status, setStatus] = useState('')
  const [page, setPage] = useState(1)
  const [modal, setModal] = useState<Vendor | 'new' | null>(null)
  const [form, setForm] = useState(blankVendor)
  const [settings, setSettings] = useState(defaultSettings)
  const [adminAccount, setAdminAccount] = useState(blankAdmin)
  const [showPassword, setShowPassword] = useState(false)
  const [showConfirmation, setShowConfirmation] = useState(false)
  const [logo, setLogo] = useState<File | null>(null)
  const [toast, setToast] = useState<{ message: string; type: 'success' | 'error' } | null>(null)

  const query = useQuery({
    queryKey: ['vendors'],
    queryFn: async () => (await apiClient.get<Vendor[]>('/vendors/')).data,
  })

  const emailValid = /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(adminAccount.email)
  const passwordMismatch = adminAccount.confirm_password.length > 0
    && adminAccount.password !== adminAccount.confirm_password
  const adminAccountInvalid = modal === 'new' && (
    !adminAccount.full_name.trim()
    || !emailValid
    || !adminAccount.phone_number.trim()
    || adminAccount.password.length < 8
    || !adminAccount.confirm_password
    || passwordMismatch
  )

  const save = useMutation({
    mutationFn: async () => {
      const data = new FormData()
      Object.entries(form).forEach(([key, value]) => {
        if ((value !== '' || key === 'hostname') && key !== 'vendor_admin') {
          data.append(key, String(value))
        }
      })
      if (form.vendor_admin) data.append('vendor_admin', form.vendor_admin)
      data.append('operational_settings', JSON.stringify(settings))
      if (modal === 'new') data.append('vendor_admin_account', JSON.stringify(adminAccount))
      if (logo) data.append('logo', logo)
      if (modal === 'new') {
        return apiClient.post('/vendors/', data, { headers: { 'Content-Type': 'multipart/form-data' } })
      }
      return apiClient.patch(`/vendors/${(modal as Vendor).id}/`, data, { headers: { 'Content-Type': 'multipart/form-data' } })
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['vendors'] })
      setModal(null)
      setToast({ message: modal === 'new' ? 'Vendor and administrator account saved successfully.' : 'Vendor saved successfully.', type: 'success' })
    },
    onError: (error) => setToast({ message: errorMessage(error), type: 'error' }),
  })

  const filtered = useMemo(() => {
    const term = search.trim().toLowerCase()
    return (query.data ?? []).filter((vendor) => (
      (!status || vendor.status === status)
      && (!term || [vendor.business_name, vendor.hostname ?? '', vendor.contact_person, vendor.email, vendor.phone_number]
        .some((value) => value?.toLowerCase().includes(term)))
    ))
  }, [query.data, search, status])
  const pageSize = 10
  const rows = filtered.slice((page - 1) * pageSize, page * pageSize)

  function open(vendor?: Vendor) {
    if (vendor) {
      setForm({
        business_name: vendor.business_name,
        hostname: vendor.hostname ?? '',
        contact_person: vendor.contact_person,
        phone_number: vendor.phone_number,
        email: vendor.email,
        physical_address: vendor.physical_address,
        operating_areas: vendor.operating_areas,
        status: vendor.status,
        vendor_admin: vendor.vendor_admin ?? '',
      })
      setSettings(vendor.operational_settings ?? defaultSettings)
      setAdminAccount(blankAdmin)
      setModal(vendor)
      return
    }
    setForm(blankVendor)
    setSettings(defaultSettings)
    setAdminAccount(blankAdmin)
    setShowPassword(false)
    setShowConfirmation(false)
    setLogo(null)
    setModal('new')
  }

  async function changeStatus(vendor: Vendor, next: string) {
    try {
      await apiClient.patch(`/vendors/${vendor.id}/`, { status: next })
      await queryClient.invalidateQueries({ queryKey: ['vendors'] })
      setToast({ message: `Vendor ${next.toLowerCase()} successfully.`, type: 'success' })
    } catch (error) {
      setToast({ message: errorMessage(error), type: 'error' })
    }
  }

  return (
    <div className="mx-auto max-w-[1440px] space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="text-sm font-semibold text-[#EC008C]">Network partners</p>
          <h1 className="mt-1 text-2xl font-bold text-slate-900">Vendor management</h1>
          <p className="mt-1 text-sm text-slate-500">Register and monitor Easybox vendor accounts.</p>
        </div>
        <Button onClick={() => open()}><Plus className="mr-2 h-4 w-4" />Add vendor</Button>
      </div>

      <Card className="p-4">
        <div className="flex flex-col gap-3 sm:flex-row">
          <label className="relative flex-1">
            <Search className="absolute left-3 top-3 h-4 w-4 text-slate-400" />
            <input value={search} onChange={(event) => { setSearch(event.target.value); setPage(1) }} placeholder="Search vendors" className="h-10 w-full rounded-lg border border-slate-200 pl-9 pr-3 text-sm outline-none focus:border-[#EC008C]" />
          </label>
          <select value={status} onChange={(event) => { setStatus(event.target.value); setPage(1) }} className="h-10 rounded-lg border border-slate-200 px-3 text-sm">
            <option value="">All statuses</option>
            {statuses.map((value) => <option key={value}>{value}</option>)}
          </select>
        </div>
      </Card>

      {query.isLoading ? <LoadingPanel /> : query.isError ? <ErrorPanel message={errorMessage(query.error)} onRetry={() => query.refetch()} /> : filtered.length === 0 ? <EmptyPanel title="No vendors found" message="Try changing your search or status filter." /> : (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[820px] text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500"><tr><th className="px-5 py-3">Vendor</th><th className="px-5 py-3">Contact</th><th className="px-5 py-3">Areas</th><th className="px-5 py-3">Status</th><th className="px-5 py-3">Action</th></tr></thead>
              <tbody className="divide-y divide-slate-100">
                {rows.map((vendor) => <tr key={vendor.id} className="hover:bg-slate-50">
                  <td className="px-5 py-4"><div className="flex items-center gap-3">{vendor.logo ? <img src={vendor.logo} alt="" className="h-10 w-10 rounded-lg object-cover" /> : <span className="grid h-10 w-10 place-items-center rounded-lg bg-fuchsia-50 text-[#C80078]"><Building2 className="h-5 w-5" /></span>}<div><p className="font-semibold text-slate-900">{vendor.business_name}</p><p className="text-xs text-slate-500">{vendor.email || 'No email'}</p></div></div></td>
                  <td className="px-5 py-4"><p>{vendor.contact_person}</p><p className="text-xs text-slate-500">{vendor.phone_number}</p></td>
                  <td className="max-w-52 px-5 py-4 text-slate-600">{vendor.operating_areas || '—'}</td>
                  <td className="px-5 py-4"><span className="rounded-full bg-slate-100 px-2.5 py-1 text-xs font-semibold">{vendor.status}</span></td>
                  <td className="px-5 py-4"><div className="flex gap-2"><Button variant="secondary" onClick={() => open(vendor)} className="h-9 px-3">Edit</Button>{vendor.status === 'ACTIVE' ? <Button variant="secondary" onClick={() => changeStatus(vendor, 'SUSPENDED')} className="h-9 px-3">Suspend</Button> : vendor.status === 'ARCHIVED' ? null : <Button variant="secondary" onClick={() => changeStatus(vendor, 'ACTIVE')} className="h-9 px-3">Activate</Button>}<Button variant="ghost" onClick={() => changeStatus(vendor, 'ARCHIVED')} className="h-9 px-2">Archive</Button></div></td>
                </tr>)}
              </tbody>
            </table>
          </div>
          <div className="px-5"><Pagination page={page} pageSize={pageSize} total={filtered.length} onPageChange={setPage} /></div>
        </Card>
      )}

      <Modal
        open={modal !== null}
        title={modal === 'new' ? 'Register vendor' : 'Edit vendor'}
        onClose={() => setModal(null)}
        footer={<div className="flex justify-end gap-3"><Button variant="secondary" onClick={() => setModal(null)}>Cancel</Button><Button onClick={() => save.mutate()} disabled={save.isPending || settings.payment_methods.length === 0 || adminAccountInvalid}>{save.isPending ? 'Saving…' : 'Save vendor'}</Button></div>}
      >
        <div className="max-h-[70vh] space-y-5 overflow-y-auto pr-1">
          <section className="grid gap-4 sm:grid-cols-2">
            {(['business_name', 'hostname', 'contact_person', 'phone_number', 'email', 'physical_address', 'operating_areas'] as const).map((key) => <label key={key} className="text-sm font-medium text-slate-700">{key.replaceAll('_', ' ').replace(/^\w/, (letter) => letter.toUpperCase())}<input value={form[key]} onChange={(event) => setForm({ ...form, [key]: event.target.value })} className="mt-1 h-10 w-full rounded-lg border border-slate-200 px-3 font-normal outline-none focus:border-[#EC008C]" required={key === 'business_name' || key === 'contact_person' || key === 'phone_number'} /></label>)}
          </section>

          {modal === 'new' && <section className="rounded-xl border border-[#E8DDF2] bg-[#FCFAFE] p-4 sm:p-5">
            <h2 className="font-semibold text-slate-900">Vendor Administrator Account</h2>
            <p className="mt-1 text-xs leading-5 text-slate-500">Create the first administrator now. Share the initial password securely outside Easybox.</p>
            <div className="mt-4 grid gap-4 sm:grid-cols-2">
              <label className="text-sm font-medium text-slate-700 sm:col-span-2">Full name<input value={adminAccount.full_name} onChange={(event) => setAdminAccount({ ...adminAccount, full_name: event.target.value })} autoComplete="name" className="mt-1 h-10 w-full rounded-lg border border-slate-200 px-3 font-normal" required /></label>
              <label className="text-sm font-medium text-slate-700">Email address<input type="email" value={adminAccount.email} onChange={(event) => setAdminAccount({ ...adminAccount, email: event.target.value })} autoComplete="email" className="mt-1 h-10 w-full rounded-lg border border-slate-200 px-3 font-normal" required />{adminAccount.email.length > 0 && !emailValid && <span role="alert" className="mt-1 block text-xs text-rose-700">Enter a valid email address.</span>}</label>
              <label className="text-sm font-medium text-slate-700">Phone number<input type="tel" value={adminAccount.phone_number} onChange={(event) => setAdminAccount({ ...adminAccount, phone_number: event.target.value })} autoComplete="tel" className="mt-1 h-10 w-full rounded-lg border border-slate-200 px-3 font-normal" required /></label>
              <label className="text-sm font-medium text-slate-700">Initial password<span className="relative mt-1 block"><input type={showPassword ? 'text' : 'password'} value={adminAccount.password} onChange={(event) => setAdminAccount({ ...adminAccount, password: event.target.value })} autoComplete="new-password" minLength={8} className="h-10 w-full rounded-lg border border-slate-200 px-3 pr-10 font-normal" required /><button type="button" aria-label={showPassword ? 'Hide initial password' : 'Show initial password'} onClick={() => setShowPassword(!showPassword)} className="absolute inset-y-0 right-2 text-slate-500">{showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}</button></span>{adminAccount.password.length > 0 && adminAccount.password.length < 8 && <span role="alert" className="mt-1 block text-xs text-rose-700">Password must be at least 8 characters.</span>}</label>
              <label className="text-sm font-medium text-slate-700">Confirm password<span className="relative mt-1 block"><input type={showConfirmation ? 'text' : 'password'} value={adminAccount.confirm_password} onChange={(event) => setAdminAccount({ ...adminAccount, confirm_password: event.target.value })} autoComplete="new-password" minLength={8} className="h-10 w-full rounded-lg border border-slate-200 px-3 pr-10 font-normal" required /><button type="button" aria-label={showConfirmation ? 'Hide confirmation password' : 'Show confirmation password'} onClick={() => setShowConfirmation(!showConfirmation)} className="absolute inset-y-0 right-2 text-slate-500">{showConfirmation ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}</button></span>{passwordMismatch && <span role="alert" className="mt-1 block text-xs text-rose-700">Passwords do not match.</span>}</label>
            </div>
          </section>}

          <section className="rounded-xl border border-slate-200 p-4">
            <h2 className="font-semibold text-slate-900">Order setup</h2>
            <p className="mt-1 text-xs text-slate-500">Selecting Shopify or API does not connect an external service.</p>
            <div className="mt-3 grid gap-3 sm:grid-cols-2">{(['order_source', 'order_management'] as const).map((key) => <label key={key} className="text-sm font-medium text-slate-700">{key === 'order_source' ? 'Order source' : 'Order management'}<select value={settings[key]} onChange={(event) => setSettings({ ...settings, [key]: event.target.value })} className="mt-1 h-10 w-full rounded-lg border border-slate-200 px-3">{settingOptions[key].map((value) => <option key={value} value={value}>{value.replaceAll('_', ' ')}</option>)}</select></label>)}</div>
          </section>

          <section className="rounded-xl border border-slate-200 p-4">
            <h2 className="font-semibold text-slate-900">Delivery operations</h2>
            <div className="mt-3 grid gap-3 sm:grid-cols-2">{(['rider_management', 'dispatch_management', 'delivery_updates'] as const).map((key) => <label key={key} className="text-sm font-medium text-slate-700">{key.replaceAll('_', ' ').replace(/^\w/, (letter) => letter.toUpperCase())}<select value={settings[key]} onChange={(event) => setSettings({ ...settings, [key]: event.target.value })} className="mt-1 h-10 w-full rounded-lg border border-slate-200 px-3">{settingOptions[key].map((value) => <option key={value} value={value}>{value.replaceAll('_', ' ')}</option>)}</select></label>)}</div>
          </section>

          <section className="rounded-xl border border-slate-200 p-4">
            <h2 className="font-semibold text-slate-900">Access and payment</h2>
            <div className="mt-3 flex flex-wrap gap-x-6 gap-y-3 text-sm">{(['COD', 'MPESA'] as const).map((method) => <label key={method} className="flex items-center gap-2"><input type="checkbox" checked={settings.payment_methods.includes(method)} onChange={(event) => setSettings({ ...settings, payment_methods: event.target.checked ? [...settings.payment_methods, method] : settings.payment_methods.filter((value) => value !== method) })} />{method === 'MPESA' ? 'M-Pesa' : 'COD'}</label>)}<label className="flex items-center gap-2"><input type="checkbox" checked={settings.otp_authentication_enabled} onChange={(event) => setSettings({ ...settings, otp_authentication_enabled: event.target.checked })} />OTP authentication</label><label className="flex items-center gap-2"><input type="checkbox" checked={settings.vendor_portal_enabled} onChange={(event) => setSettings({ ...settings, vendor_portal_enabled: event.target.checked })} />Vendor portal enabled</label></div>
            {settings.payment_methods.length === 0 && <p role="alert" className="mt-2 text-xs text-rose-700">Choose at least one payment method.</p>}
          </section>

          <label className="block text-sm font-medium text-slate-700">Vendor status<select value={form.status} onChange={(event) => setForm({ ...form, status: event.target.value })} className="mt-1 h-10 w-full rounded-lg border border-slate-200 px-3 font-normal">{statuses.map((value) => <option key={value}>{value}</option>)}</select></label>
          <label className="block text-sm font-medium text-slate-700">Logo<input type="file" accept="image/*" onChange={(event) => setLogo(event.target.files?.[0] ?? null)} className="mt-1 block w-full text-sm" /></label>
        </div>
      </Modal>
      {toast && <Toast {...toast} onClose={() => setToast(null)} />}
    </div>
  )
}
