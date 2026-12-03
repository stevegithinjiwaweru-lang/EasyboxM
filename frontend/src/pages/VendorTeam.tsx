import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { isAxiosError } from 'axios'
import { Plus, Search, UserRound } from 'lucide-react'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { Modal } from '../components/ui/Modal'
import { Toast } from '../components/ui/Toast'
import { EmptyPanel, ErrorPanel, LoadingPanel } from '../components/ui/StatePanel'
import { Pagination } from '../components/ui/Pagination'
import { apiClient } from '../lib/apiClient'
import { useAuth } from '../auth/useAuth'
import { userQueryScope } from '../auth/queryScope'
import type { ApiErrorResponse } from '../types/api'

type TeamUser = { id: string; first_name: string; last_name: string; phone_number: string; email: string | null; role: 'VENDOR_ADMIN' | 'DISPATCHER'; is_active: boolean }
const initialForm = { first_name: '', last_name: '', phone_number: '', email: '', password: '', role: 'DISPATCHER' as TeamUser['role'] }

function message(error: unknown) {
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

export default function VendorTeam() {
  const { user } = useAuth()
  const scope = userQueryScope(user)
  const queryClient = useQueryClient()
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const [form, setForm] = useState(initialForm)
  const [selected, setSelected] = useState<TeamUser | 'new' | null>(null)
  const [toast, setToast] = useState<{ message: string; type: 'success' | 'error' } | null>(null)
  const users = useQuery({
    queryKey: ['vendor-team', ...scope],
    queryFn: async () => (await apiClient.get<TeamUser[]>('/auth/users/')).data,
  })
  const mutation = useMutation({
    mutationFn: async () => selected === 'new'
      ? apiClient.post('/auth/users/', form)
      : apiClient.patch(`/auth/users/${(selected as TeamUser).id}/`, {
        first_name: form.first_name,
        last_name: form.last_name,
        phone_number: form.phone_number,
        email: form.email || null,
        role: form.role,
        ...(form.password ? { password: form.password } : {}),
      }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['vendor-team'] })
      setSelected(null)
      setToast({ message: 'Team member saved.', type: 'success' })
    },
    onError: (error) => setToast({ message: message(error), type: 'error' }),
  })
  const filtered = useMemo(() => {
    const term = search.trim().toLowerCase()
    return (users.data ?? []).filter((user) => `${user.first_name} ${user.last_name} ${user.phone_number} ${user.email ?? ''}`.toLowerCase().includes(term))
  }, [users.data, search])

  function open(user?: TeamUser) {
    if (user) {
    setForm({ first_name: user.first_name, last_name: user.last_name, phone_number: user.phone_number, email: user.email ?? '', password: '', role: user.role })
      setSelected(user)
    } else {
      setForm(initialForm)
      setSelected('new')
    }
  }

  async function toggleActive(user: TeamUser) {
    try {
      await apiClient.patch(`/auth/users/${user.id}/`, { is_active: !user.is_active })
      await queryClient.invalidateQueries({ queryKey: ['vendor-team'] })
      setToast({ message: `${user.role === 'VENDOR_ADMIN' ? 'Vendor Admin' : 'Dispatcher'} ${user.is_active ? 'deactivated' : 'activated'}.`, type: 'success' })
    } catch (error) {
      setToast({ message: message(error), type: 'error' })
    }
  }

  return <div className="mx-auto max-w-[1300px] space-y-6"><div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between"><div><p className="text-sm font-semibold text-violet-700">Team access</p><h1 className="mt-1 text-2xl font-bold text-[#21133D]">Team & User Management</h1><p className="mt-1 text-sm text-slate-500">Manage Vendor Admin and Dispatcher accounts for your vendor.</p></div><Button onClick={() => open()}><Plus className="mr-2 h-4 w-4" />Create vendor user</Button></div>
    <Card className="p-4"><label className="relative block"><Search className="absolute left-3 top-3 h-4 w-4 text-slate-400" /><input value={search} onChange={(event) => { setSearch(event.target.value); setPage(1) }} placeholder="Search dispatchers" className="h-10 w-full rounded-lg border border-violet-100 pl-9 pr-3 text-sm focus:border-violet-400 focus:outline-none" /></label></Card>
    {users.isLoading ? <LoadingPanel /> : users.isError ? <ErrorPanel message={message(users.error)} onRetry={() => users.refetch()} /> : filtered.length === 0 ? <EmptyPanel title="No team members" message="Create a dispatcher account to give your operations team access." /> : <Card className="overflow-hidden"><div className="overflow-x-auto"><table className="w-full min-w-[700px] text-left text-sm"><thead className="bg-[#F8F6FB] text-[10px] uppercase text-slate-500"><tr><th className="px-5 py-3">Team member</th><th className="px-5 py-3">Phone</th><th className="px-5 py-3">Role</th><th className="px-5 py-3">Status</th><th className="px-5 py-3">Actions</th></tr></thead><tbody className="divide-y divide-slate-100">{filtered.slice((page - 1) * 10, page * 10).map((user) => <tr key={user.id}><td className="px-5 py-4"><div className="flex items-center gap-3"><span className="grid h-9 w-9 place-items-center rounded-full bg-violet-50 text-violet-700"><UserRound className="h-4 w-4" /></span><div><p className="font-semibold">{user.first_name} {user.last_name}</p><p className="text-xs text-slate-500">{user.email ?? 'No email'}</p></div></div></td><td className="px-5 py-4">{user.phone_number}</td><td className="px-5 py-4">{user.role}</td><td className="px-5 py-4"><span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${user.is_active ? 'bg-emerald-50 text-emerald-700' : 'bg-slate-100 text-slate-600'}`}>{user.is_active ? 'Active' : 'Inactive'}</span></td><td className="px-5 py-4"><div className="flex gap-2"><Button variant="secondary" className="h-9 px-3" onClick={() => open(user)}>Edit</Button><Button variant="secondary" className="h-9 px-3" onClick={() => toggleActive(user)}>{user.is_active ? 'Deactivate' : 'Activate'}</Button></div></td></tr>)}</tbody></table></div><div className="px-5"><Pagination page={page} pageSize={10} total={filtered.length} onPageChange={setPage} /></div></Card>}
    <Modal open={selected !== null} title={selected === 'new' ? 'Create vendor user' : 'Edit vendor user'} onClose={() => setSelected(null)} footer={<div className="flex justify-end gap-3"><Button variant="secondary" onClick={() => setSelected(null)}>Cancel</Button><Button disabled={mutation.isPending} onClick={() => mutation.mutate()}>{mutation.isPending ? 'Saving…' : 'Save user'}</Button></div>}><div className="grid gap-4 sm:grid-cols-2">{(['first_name', 'last_name', 'phone_number', 'email'] as const).map((name) => <label key={name} className="text-sm font-medium text-slate-700">{name.replaceAll('_', ' ').replace(/^\w/, (letter) => letter.toUpperCase())}<input required={name !== 'email' || form.role === 'VENDOR_ADMIN'} type={name === 'email' ? 'email' : 'text'} value={form[name]} onChange={(event) => setForm({ ...form, [name]: event.target.value })} className="mt-1 h-10 w-full rounded-lg border border-slate-200 px-3 font-normal" /></label>)}</div>{selected !== null && <label className="mt-4 block text-sm font-medium text-slate-700">Role<select value={form.role} onChange={(event) => setForm({ ...form, role: event.target.value as TeamUser['role'] })} className="mt-1 h-10 w-full rounded-lg border border-slate-200 px-3 font-normal"><option value="DISPATCHER">Dispatcher</option><option value="VENDOR_ADMIN">Vendor Admin</option></select></label>}<label className="mt-4 block text-sm font-medium text-slate-700">{selected === 'new' ? 'Temporary password' : 'Reset password (optional)'}<input required={selected === 'new'} type="password" value={form.password} onChange={(event) => setForm({ ...form, password: event.target.value })} className="mt-1 h-10 w-full rounded-lg border border-slate-200 px-3 font-normal" /></label><p className="mt-3 text-xs text-slate-500">Vendor users are limited to this vendor. Dispatchers receive branch access only through explicit assignments.</p></Modal>
    {toast && <Toast {...toast} onClose={() => setToast(null)} />}
  </div>
}
