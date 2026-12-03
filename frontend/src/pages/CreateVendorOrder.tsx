import { useEffect, useState, type FormEvent } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { isAxiosError } from 'axios'
import { useNavigate } from 'react-router-dom'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { Toast } from '../components/ui/Toast'
import { EmptyPanel, ErrorPanel, LoadingPanel } from '../components/ui/StatePanel'
import { apiClient } from '../lib/apiClient'
import { useAuth } from '../auth/useAuth'
import type { ApiErrorResponse } from '../types/api'
import { useBranchSelection, type AssignedBranch } from '../auth/BranchContext'
import { userQueryScope } from '../auth/queryScope'

const initialForm = {
  customer_name: '',
  customer_phone: '',
  customer_email: '',
  delivery_address: '',
  delivery_area: '',
  delivery_instructions: '',
  notes: '',
  total_amount: '',
  delivery_fee: '',
  payment_method: 'COD',
}

type Vendor = { id: string; business_name: string; status: string }

function message(error: unknown) {
  if (isAxiosError<ApiErrorResponse>(error)) {
    const detail = error.response?.data?.detail ?? error.response?.data?.message
    if (typeof detail === 'string') return detail
    if (detail && typeof detail === 'object') {
      const firstError = Object.values(detail).flat()[0]
      if (typeof firstError === 'string') return firstError
    }
  }
  return error instanceof Error ? error.message : 'Unable to create the order.'
}

export default function CreateVendorOrder() {
  const { user } = useAuth()
  const scope = userQueryScope(user)
  const { branches: assignedBranches, selectedBranchId, setSelectedBranchId, isLoading: assignmentsLoading, refreshBranches } = useBranchSelection()
  const navigate = useNavigate()
  const superAdmin = user?.role === 'SUPER_ADMIN'
  const dispatcher = user?.role === 'DISPATCHER'
  const vendorAdmin = user?.role === 'VENDOR_ADMIN'
  const [form, setForm] = useState(initialForm)
  const [vendorId, setVendorId] = useState(user?.vendor?.id ?? '')
  const [branchId, setBranchId] = useState(selectedBranchId)
  const [toast, setToast] = useState<{ message: string; type: 'success' | 'error' } | null>(null)

  const vendors = useQuery({
    queryKey: ['order-create-vendors', ...scope],
    queryFn: async () => (await apiClient.get<Vendor[]>('/vendors/')).data.filter((vendor) => vendor.status === 'ACTIVE'),
    enabled: superAdmin,
  })
  const vendorBranches = useQuery({
    queryKey: ['order-create-branches', ...scope, vendorId],
    queryFn: async () => (await apiClient.get<AssignedBranch[]>(
      '/vendors/configuration/branches/',
      { params: superAdmin ? { vendor_id: vendorId } : {} },
    )).data.filter((branch) => branch.status === 'ACTIVE'),
    enabled: (vendorAdmin || superAdmin) && Boolean(superAdmin ? vendorId : user?.vendor?.id),
  })
  const branches = dispatcher ? assignedBranches.filter((branch) => branch.status === 'ACTIVE') : vendorBranches.data ?? []
  const chosenBranchId = branchId

  useEffect(() => {
    if (user?.role === 'VENDOR_ADMIN') setVendorId(user.vendor?.id ?? '')
  }, [user])

  useEffect(() => {
    if (dispatcher) setBranchId(selectedBranchId)
  }, [dispatcher, selectedBranchId])

  useEffect(() => {
    if (!branches.length) {
      if (branchId) setBranchId('')
      return
    }
    if (!branches.some((branch) => branch.id === branchId)) {
      const nextBranch = branches.find((branch) => branch.id === selectedBranchId) ?? branches[0]
      setBranchId(nextBranch.id)
      if (dispatcher) void setSelectedBranchId(nextBranch.id)
    }
  }, [branches, branchId, dispatcher, selectedBranchId, setSelectedBranchId])

  const create = useMutation({
    mutationFn: async () => {
      const orderVendorId = superAdmin ? vendorId : user?.vendor?.id
      if (!orderVendorId) throw new Error('Select a vendor before creating this order.')
      if (!chosenBranchId || !branches.some((branch) => branch.id === chosenBranchId)) {
        throw new Error('Select an active branch that is available to your account.')
      }
      if (!['SUPER_ADMIN', 'VENDOR_ADMIN', 'DISPATCHER'].includes(user?.role ?? '')) {
        throw new Error('Your account cannot create orders.')
      }
      return apiClient.post('/orders/', {
        ...form,
        vendor: orderVendorId,
        branch: chosenBranchId,
        source: 'MANUAL',
      })
    },
    onSuccess: (response) => {
      setToast({ message: `Order ${response.data.order_number} created.`, type: 'success' })
      const destination = dispatcher ? '/dispatcher/orders/history' : superAdmin ? '/super-admin/orders' : '/vendor/orders'
      window.setTimeout(() => navigate(destination), 400)
    },
    onError: async (error) => {
      if (dispatcher && isAxiosError(error)) {
        const status = error.response?.status
        const responseData = error.response?.data as Record<string, unknown> | undefined
        const branchRejected = Boolean(responseData?.branch) || status === 403 || status === 404
        if (branchRejected) {
          await refreshBranches()
          setToast({ message: 'Branch access changed. Your assignments were refreshed; select an available branch and try again.', type: 'error' })
          return
        }
      }
      setToast({ message: message(error), type: 'error' })
    },
  })

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    create.mutate()
  }

  const branchesLoading = dispatcher ? assignmentsLoading : vendorBranches.isLoading
  const branchError = dispatcher ? null : vendorBranches.error
  if (!user) return <LoadingPanel message="Loading account…" />

  return <div className="mx-auto max-w-4xl space-y-6"><div><p className="text-sm font-semibold text-violet-700">Order operations</p><h1 className="mt-1 text-2xl font-bold text-[#21133D]">Create order</h1><p className="mt-1 text-sm text-slate-500">Enter delivery and payment details. Easybox assigns a unique order number.</p></div>
    {superAdmin && <label className="block text-sm font-medium text-slate-700">Vendor<select aria-label="Order vendor" value={vendorId} onChange={(event) => { setVendorId(event.target.value); setBranchId('') }} required className="mt-1 h-11 w-full rounded-lg border border-slate-200 bg-white px-3"><option value="">Select vendor</option>{(vendors.data ?? []).map((vendor) => <option key={vendor.id} value={vendor.id}>{vendor.business_name}</option>)}</select></label>}
    {vendors.isError && <ErrorPanel message={message(vendors.error)} onRetry={() => void vendors.refetch()} />}
    {branchError && <ErrorPanel message={message(branchError)} onRetry={() => void vendorBranches.refetch()} />}
    {branchesLoading ? <LoadingPanel message="Loading available branches…" /> : branches.length === 0 ? <EmptyPanel title="No active branches available" message={dispatcher ? 'Your Dispatcher account has no active branch assignments. Ask your Vendor Admin to assign you to an active branch.' : superAdmin && !vendorId ? 'Select a vendor to see its active branches.' : 'Your vendor needs an active branch before a new order can be created.'} /> : <Card className="p-5"><label className="block text-sm font-semibold text-slate-800">Branch<select aria-label="Order branch" value={chosenBranchId} onChange={(event) => { setBranchId(event.target.value); if (dispatcher) void setSelectedBranchId(event.target.value) }} required className="mt-1 h-11 w-full rounded-lg border border-slate-200 bg-white px-3 font-normal"><option value="">Select active branch</option>{branches.map((branch) => <option key={branch.id} value={branch.id}>{branch.name} · {branch.code}</option>)}</select></label>{dispatcher && <p className="mt-2 text-xs text-slate-500">Only your active branch assignments are available.</p>}</Card>}
    <Card className="p-5 sm:p-7"><form onSubmit={submit} className="space-y-6">
      <section><h2 className="font-bold text-slate-800">Customer information</h2><div className="mt-4 grid gap-4 sm:grid-cols-2">{[
        ['customer_name', 'Customer name', 'text'],
        ['customer_phone', 'Phone number', 'tel'],
        ['customer_email', 'Email address (optional)', 'email'],
      ].map(([name, label, type]) => <label key={name} className={`text-sm font-medium text-slate-700 ${name === 'customer_email' ? 'sm:col-span-2' : ''}`}>{label}<input type={type} required={name !== 'customer_email'} value={form[name as keyof typeof form]} onChange={(event) => setForm({ ...form, [name]: event.target.value })} className="mt-1 h-11 w-full rounded-lg border border-slate-200 px-3 outline-none focus:border-violet-500" /></label>)}</div></section>
      <section className="border-t border-slate-100 pt-5"><h2 className="font-bold text-slate-800">Delivery information</h2><div className="mt-4 grid gap-4 sm:grid-cols-2"><label className="text-sm font-medium text-slate-700 sm:col-span-2">Delivery address<textarea required value={form.delivery_address} onChange={(event) => setForm({ ...form, delivery_address: event.target.value })} className="mt-1 min-h-20 w-full rounded-lg border border-slate-200 p-3 outline-none focus:border-violet-500" /></label><label className="text-sm font-medium text-slate-700">Delivery area<input required value={form.delivery_area} onChange={(event) => setForm({ ...form, delivery_area: event.target.value })} className="mt-1 h-11 w-full rounded-lg border border-slate-200 px-3 outline-none focus:border-violet-500" /></label><label className="text-sm font-medium text-slate-700">Delivery instructions<textarea value={form.delivery_instructions} onChange={(event) => setForm({ ...form, delivery_instructions: event.target.value })} className="mt-1 min-h-11 w-full rounded-lg border border-slate-200 p-3 outline-none focus:border-violet-500" /></label><label className="text-sm font-medium text-slate-700 sm:col-span-2">Order description / notes<textarea value={form.notes} onChange={(event) => setForm({ ...form, notes: event.target.value })} className="mt-1 min-h-20 w-full rounded-lg border border-slate-200 p-3 outline-none focus:border-violet-500" /></label></div></section>
      <section className="border-t border-slate-100 pt-5"><h2 className="font-bold text-slate-800">Payment</h2><div className="mt-4 grid gap-4 sm:grid-cols-3"><label className="text-sm font-medium text-slate-700">Customer payment (KSh)<input type="number" min="0" step="0.01" required value={form.total_amount} onChange={(event) => setForm({ ...form, total_amount: event.target.value })} className="mt-1 h-11 w-full rounded-lg border border-slate-200 px-3 outline-none focus:border-violet-500" /></label><label className="text-sm font-medium text-slate-700">Delivery fee (KSh)<input type="number" min="0" step="0.01" value={form.delivery_fee} onChange={(event) => setForm({ ...form, delivery_fee: event.target.value })} className="mt-1 h-11 w-full rounded-lg border border-slate-200 px-3 outline-none focus:border-violet-500" /></label><label className="text-sm font-medium text-slate-700">Payment type<select value={form.payment_method} onChange={(event) => setForm({ ...form, payment_method: event.target.value })} className="mt-1 h-11 w-full rounded-lg border border-slate-200 px-3"><option value="COD">Cash on delivery</option><option value="MPESA">M-Pesa</option></select></label></div></section>
      <div className="flex justify-end gap-3 border-t border-slate-100 pt-5"><Button type="button" variant="secondary" onClick={() => navigate(-1)}>Cancel</Button><Button type="submit" disabled={create.isPending || branchesLoading || !chosenBranchId || (superAdmin && !vendorId) || !(superAdmin || vendorAdmin || dispatcher)}>{create.isPending ? 'Creating…' : 'Create order'}</Button></div>
    </form></Card>
    {toast && <Toast {...toast} onClose={() => setToast(null)} />}
  </div>
}
