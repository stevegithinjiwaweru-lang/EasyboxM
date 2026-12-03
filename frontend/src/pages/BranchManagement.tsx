import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { isAxiosError } from 'axios'
import { Building2, Pencil, Plus, UserRound, UserRoundMinus, UserRoundPlus } from 'lucide-react'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { Modal } from '../components/ui/Modal'
import { Toast } from '../components/ui/Toast'
import { EmptyPanel, ErrorPanel, LoadingPanel } from '../components/ui/StatePanel'
import { apiClient } from '../lib/apiClient'
import type { AssignedBranch } from '../auth/BranchContext'
import type { ApiErrorResponse } from '../types/api'
import { useAuth } from '../auth/useAuth'
import { userQueryScope } from '../auth/queryScope'

type Dispatcher = { id: string; first_name: string; last_name: string; phone_number: string; is_active: boolean; role: string; vendor: string | null }
type Vendor = { id: string; business_name: string }
type Assignment = { id: number; dispatcher: string; dispatcher_name: string; dispatcher_phone: string; dispatcher_is_active: boolean; is_active: boolean; assigned_at: string; revoked_at: string | null }
type BranchForm = { name: string; code: string; physical_location: string; contact_person: string; contact_phone: string; contact_email: string; status: 'ACTIVE' | 'INACTIVE'; initial_dispatcher_ids: string[] }

const blankForm: BranchForm = { name: '', code: '', physical_location: '', contact_person: '', contact_phone: '', contact_email: '', status: 'ACTIVE', initial_dispatcher_ids: [] }

function errorMessage(error: unknown) {
  if (isAxiosError<ApiErrorResponse>(error)) {
    const data = error.response?.data
    if (typeof data?.detail === 'string') return data.detail
    if (data && typeof data === 'object') {
      const first = Object.values(data).flat()[0]
      if (typeof first === 'string') return first
    }
  }
  return error instanceof Error ? error.message : 'Unable to complete the request.'
}

function BranchAssignments({ branch, dispatchers, onError, superAdmin }: { branch: AssignedBranch; dispatchers: Dispatcher[]; onError: (message: string) => void; superAdmin: boolean }) {
  const { user } = useAuth()
  const scope = userQueryScope(user)
  const qc = useQueryClient()
  const [dispatcherId, setDispatcherId] = useState('')
  const params = superAdmin ? { vendor_id: branch.vendor } : {}
  const assignments = useQuery({
    queryKey: ['branch-dispatchers', ...scope, branch.vendor, branch.id],
    queryFn: async () => (await apiClient.get<Assignment[]>(`/vendors/configuration/branches/${branch.id}/dispatchers/`, { params })).data,
  })
  const assign = useMutation({
    mutationFn: async () => apiClient.post(`/vendors/configuration/branches/${branch.id}/dispatchers/`, { dispatcher: dispatcherId }, { params }),
    onSuccess: async () => { setDispatcherId(''); await qc.invalidateQueries({ queryKey: ['branch-dispatchers', ...scope, branch.vendor, branch.id] }); await qc.invalidateQueries({ queryKey: ['vendor-branches'] }); await qc.invalidateQueries({ queryKey: ['available-branches'] }) },
    onError: (error) => onError(errorMessage(error)),
  })
  const revoke = useMutation({
    mutationFn: async (assignmentId: number) => apiClient.delete(`/vendors/configuration/branches/${branch.id}/dispatchers/${assignmentId}/`, { params }),
    onSuccess: async () => { await qc.invalidateQueries({ queryKey: ['branch-dispatchers', ...scope, branch.vendor, branch.id] }); await qc.invalidateQueries({ queryKey: ['vendor-branches'] }); await qc.invalidateQueries({ queryKey: ['available-branches'] }) },
    onError: (error) => onError(errorMessage(error)),
  })
  const active = assignments.data?.filter((item) => item.is_active && item.dispatcher_is_active) ?? []
  const available = dispatchers.filter((user) => user.is_active && user.role === 'DISPATCHER' && user.vendor === branch.vendor && !active.some((item) => item.dispatcher === user.id))

  return <div className="mt-4 rounded-xl border border-violet-100 bg-violet-50/50 p-4">
    <div className="flex items-center gap-2 text-sm font-semibold text-slate-800"><UserRound className="h-4 w-4 text-violet-700" />Assigned dispatchers <span className="rounded-full bg-white px-2 py-0.5 text-xs">{active.length}</span></div>
    {assignments.isLoading ? <p className="mt-3 text-xs text-slate-500">Loading assignments…</p> : assignments.isError ? <p role="alert" className="mt-3 text-xs text-rose-700">{errorMessage(assignments.error)}</p> : active.length ? <ul className="mt-3 divide-y divide-violet-100">{active.map((item) => <li key={item.id} className="flex items-center justify-between gap-3 py-2 text-sm"><span>{item.dispatcher_name} <span className="text-xs text-slate-500">{item.dispatcher_phone}</span></span><button type="button" aria-label={`Remove ${item.dispatcher_name}`} onClick={() => revoke.mutate(item.id)} disabled={revoke.isPending} className="rounded p-1.5 text-rose-700 hover:bg-rose-50"><UserRoundMinus className="h-4 w-4" /></button></li>)}</ul> : <p className="mt-3 text-xs text-amber-800">No active Dispatcher assignment. This branch must be staffed before activation.</p>}
    <div className="mt-3 flex gap-2"><select aria-label={`Choose dispatcher for ${branch.name}`} value={dispatcherId} onChange={(event) => setDispatcherId(event.target.value)} disabled={branch.status !== 'ACTIVE' || available.length === 0} className="h-9 min-w-0 flex-1 rounded-lg border border-violet-200 bg-white px-2 text-sm"><option value="">{branch.status !== 'ACTIVE' ? 'Activate branch to assign' : available.length ? 'Select dispatcher' : 'No available dispatchers'}</option>{available.map((user) => <option key={user.id} value={user.id}>{user.first_name} {user.last_name} · {user.phone_number}</option>)}</select><Button variant="secondary" className="h-9 px-3" disabled={!dispatcherId || assign.isPending || branch.status !== 'ACTIVE'} onClick={() => assign.mutate()}><UserRoundPlus className="h-4 w-4" />Assign</Button></div>
  </div>
}

export default function BranchManagement() {
  const { user } = useAuth()
  const scope = userQueryScope(user)
  const superAdmin = user?.role === 'SUPER_ADMIN'
  const qc = useQueryClient()
  const [selectedVendorId, setSelectedVendorId] = useState('')
  const [editing, setEditing] = useState<AssignedBranch | 'new' | null>(null)
  const [form, setForm] = useState<BranchForm>(blankForm)
  const [toast, setToast] = useState<{ message: string; type: 'success' | 'error' } | null>(null)
  const vendors = useQuery({
    queryKey: ['branch-management-vendors', ...scope],
    queryFn: async () => (await apiClient.get<Vendor[]>('/vendors/')).data,
    enabled: superAdmin,
  })
  const vendorId = superAdmin ? selectedVendorId : user?.vendor?.id ?? ''
  const branches = useQuery({
    queryKey: ['vendor-branches', ...scope, vendorId],
    queryFn: async () => (await apiClient.get<AssignedBranch[]>('/vendors/configuration/branches/', { params: superAdmin ? { vendor_id: vendorId } : {} })).data,
    enabled: Boolean(vendorId),
  })
  const dispatchers = useQuery({
    queryKey: ['vendor-team', ...scope, vendorId],
    queryFn: async () => (await apiClient.get<Dispatcher[]>('/auth/users/')).data,
    enabled: Boolean(vendorId),
  })
  const save = useMutation({
    mutationFn: async () => editing === 'new'
      ? apiClient.post('/vendors/configuration/branches/', form, { params: superAdmin ? { vendor_id: vendorId } : {} })
      : apiClient.patch(`/vendors/configuration/branches/${(editing as AssignedBranch).id}/`, form, { params: superAdmin ? { vendor_id: vendorId } : {} }),
    onSuccess: async () => { await qc.invalidateQueries({ queryKey: ['vendor-branches', ...scope, vendorId] }); await qc.invalidateQueries({ queryKey: ['available-branches'] }); setEditing(null); setToast({ message: 'Branch saved.', type: 'success' }) },
    onError: (error) => setToast({ message: errorMessage(error), type: 'error' }),
  })

  function open(branch?: AssignedBranch) {
    if (!branch) { setForm(blankForm); setEditing('new'); return }
    setForm({ name: branch.name, code: branch.code, physical_location: branch.physical_location, contact_person: branch.contact_person ?? '', contact_phone: branch.contact_phone ?? '', contact_email: branch.contact_email ?? '', status: branch.status, initial_dispatcher_ids: [] })
    setEditing(branch)
  }

  function changeStatus(branch: AssignedBranch, status: BranchForm['status']) {
    setForm({ name: branch.name, code: branch.code, physical_location: branch.physical_location, contact_person: branch.contact_person ?? '', contact_phone: branch.contact_phone ?? '', contact_email: branch.contact_email ?? '', status, initial_dispatcher_ids: [] })
    setEditing(branch)
  }

  const loading = (superAdmin && vendors.isLoading) || Boolean(vendorId && (branches.isLoading || dispatchers.isLoading))
  const isExistingBranch = typeof editing === 'object' && editing !== null
  const needsInitialDispatchers = editing === 'new' || (isExistingBranch && form.status === 'ACTIVE' && editing.active_dispatcher_count === 0)
  return <div className="mx-auto max-w-6xl space-y-6">
    <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between"><div><p className="text-sm font-semibold text-violet-700">{superAdmin ? 'Platform operations' : 'Vendor operations'}</p><h1 className="mt-1 text-2xl font-bold text-[#21133D]">Branch management</h1><p className="mt-1 text-sm text-slate-500">Manage physical stores and the Dispatchers assigned to each one.</p></div><div className="flex flex-wrap items-end gap-3">{superAdmin && <label className="text-sm font-medium text-slate-700">Vendor<select aria-label="Branch vendor" value={selectedVendorId} onChange={(event) => setSelectedVendorId(event.target.value)} className="mt-1 h-10 min-w-48 rounded-lg border border-slate-200 bg-white px-3"><option value="">Select vendor</option>{(vendors.data ?? []).map((vendor) => <option key={vendor.id} value={vendor.id}>{vendor.business_name}</option>)}</select></label>}<Button onClick={() => open()} disabled={!vendorId}><Plus className="h-4 w-4" />Create branch</Button></div></div>
    {vendors.isError || branches.isError || dispatchers.isError ? <ErrorPanel message={errorMessage(vendors.error ?? branches.error ?? dispatchers.error)} onRetry={() => { void vendors.refetch(); void branches.refetch(); void dispatchers.refetch() }} /> : loading ? <LoadingPanel message="Loading branches and dispatchers…" /> : !vendorId ? <EmptyPanel title="Select a vendor" message="Choose a vendor to inspect and manage its branches." /> : !(branches.data?.length) ? <EmptyPanel title="No branches yet" message="Create a branch and assign at least one Dispatcher before activating it." /> : <div className="space-y-4">{branches.data.map((branch) => <Card key={branch.id} className="p-5 sm:p-6"><div className="flex flex-col gap-4 sm:flex-row sm:items-start"><span className="grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-violet-100 text-violet-800"><Building2 className="h-5 w-5" /></span><div className="min-w-0 flex-1"><div className="flex flex-wrap items-center gap-2"><h2 className="font-bold text-slate-900">{branch.name}</h2><span className="rounded-full bg-slate-100 px-2.5 py-1 text-[10px] font-bold text-slate-600">{branch.code}</span><span className={`rounded-full px-2.5 py-1 text-[10px] font-bold ${branch.status === 'ACTIVE' ? 'bg-emerald-50 text-emerald-700' : 'bg-amber-50 text-amber-800'}`}>{branch.status}</span><span className={`rounded-full px-2.5 py-1 text-[10px] font-bold ${branch.active_dispatcher_count ? 'bg-violet-50 text-violet-800' : 'bg-rose-50 text-rose-700'}`}>{branch.active_dispatcher_count ? `${branch.active_dispatcher_count} assigned` : 'Unstaffed'}</span></div><p className="mt-2 text-sm text-slate-600">{branch.physical_location}</p></div><div className="flex gap-2"><Button variant="secondary" className="h-9 px-3" onClick={() => open(branch)}><Pencil className="h-4 w-4" />Edit</Button><Button variant="secondary" className="h-9 px-3" onClick={() => changeStatus(branch, branch.status === 'ACTIVE' ? 'INACTIVE' : 'ACTIVE')}>{branch.status === 'ACTIVE' ? 'Suspend' : 'Activate'}</Button></div></div><BranchAssignments branch={branch} dispatchers={dispatchers.data ?? []} superAdmin={superAdmin} onError={(message) => setToast({ message, type: 'error' })} /></Card>)}</div>}
    <Modal open={editing !== null} title={editing === 'new' ? 'Create branch' : 'Edit branch'} onClose={() => setEditing(null)} footer={<div className="flex justify-end gap-3"><Button variant="secondary" onClick={() => setEditing(null)}>Cancel</Button><Button disabled={save.isPending} onClick={() => save.mutate()}>{save.isPending ? 'Saving…' : 'Save branch'}</Button></div>}>
      <div className="grid gap-4 sm:grid-cols-2">{([['name', 'Branch name'], ['code', 'Branch code'], ['contact_person', 'Contact person'], ['contact_phone', 'Contact phone'], ['contact_email', 'Contact email']] as const).map(([key, label]) => <label key={key} className="text-sm font-medium text-slate-700">{label}<input type={key === 'contact_email' ? 'email' : 'text'} value={form[key]} onChange={(event) => setForm({ ...form, [key]: event.target.value })} required={key === 'name' || key === 'code'} className="mt-1 h-10 w-full rounded-lg border border-slate-200 px-3 font-normal" /></label>)}<label className="text-sm font-medium text-slate-700">Status<select value={form.status} onChange={(event) => setForm({ ...form, status: event.target.value as BranchForm['status'] })} className="mt-1 h-10 w-full rounded-lg border border-slate-200 px-3 font-normal"><option value="ACTIVE">Active</option><option value="INACTIVE">Suspended</option></select></label><label className="text-sm font-medium text-slate-700 sm:col-span-2">Physical address<textarea value={form.physical_location} onChange={(event) => setForm({ ...form, physical_location: event.target.value })} required className="mt-1 min-h-20 w-full rounded-lg border border-slate-200 p-3 font-normal" /></label>
      {needsInitialDispatchers && <label className="text-sm font-medium text-slate-700 sm:col-span-2">Initial Dispatcher assignments<select multiple value={form.initial_dispatcher_ids} onChange={(event) => setForm({ ...form, initial_dispatcher_ids: Array.from(event.target.selectedOptions, (option) => option.value) })} className="mt-1 min-h-28 w-full rounded-lg border border-slate-200 p-2 font-normal">{(dispatchers.data ?? []).filter((candidate) => candidate.is_active && candidate.role === 'DISPATCHER' && candidate.vendor === vendorId).map((candidate) => <option key={candidate.id} value={candidate.id}>{candidate.first_name} {candidate.last_name} · {candidate.phone_number}</option>)}</select><span className="mt-1 block text-xs text-slate-500">Select one or more. An active branch must have at least one active Dispatcher.</span></label>}
      </div>
    </Modal>
    {toast && <Toast {...toast} onClose={() => setToast(null)} />}
  </div>
}
