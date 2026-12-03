import { useMemo, useState } from 'react'
import { useLocation, useNavigate, useSearchParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { isAxiosError } from 'axios'
import { Eye, Pencil, Search, Send, XCircle } from 'lucide-react'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { Modal } from '../components/ui/Modal'
import { Toast } from '../components/ui/Toast'
import { EmptyPanel, ErrorPanel, LoadingPanel } from '../components/ui/StatePanel'
import { Pagination } from '../components/ui/Pagination'
import { apiClient } from '../lib/apiClient'
import type { ApiErrorResponse } from '../types/api'
import { useBranchSelection } from '../auth/BranchContext'
import { useAuth } from '../auth/useAuth'
import { userQueryScope } from '../auth/queryScope'
import { notifyBranchAccessRevoked } from '../lib/queryClient'

type Order = {
  id: string
  order_number: string
  external_order_id: string
  source: string
  customer_name: string
  customer_phone: string
  customer_email: string
  delivery_address: string
  delivery_area: string
  delivery_instructions: string
  delivery_notes: string | null
  notes: string
  rider_name: string | null
  status: string
  payment_method: string
  payment_status: string
  total_amount: string
  delivery_fee: string
  created_at: string
}

type Activity = { id: number; action: string; actor: string | null; created_at: string; previous_values: object; new_values: object }

const orderStatuses = ['PENDING', 'CONFIRMED', 'PROCESSING', 'READY_FOR_PICKUP', 'ASSIGNED', 'PICKED_UP', 'IN_TRANSIT', 'DELIVERED', 'FAILED', 'CANCELLED']
const routeFilters: Record<string, string> = {
  new: 'PENDING',
  processing: 'PROCESSING',
  ready: 'READY_FOR_PICKUP',
  queue: 'READY_FOR_PICKUP',
  out: 'IN_TRANSIT',
  completed: 'DELIVERED',
  failed: 'FAILED',
}
const labels: Record<string, string> = {
  new: 'New Orders',
  processing: 'Processing Orders',
  ready: 'Ready for Dispatch',
  queue: 'Rider Allocation Queue',
  out: 'Out for Delivery',
  completed: 'Completed Deliveries',
  failed: 'Failed Deliveries',
  history: 'Order History',
}

function message(error: unknown) {
  if (isAxiosError<ApiErrorResponse>(error)) {
    const detail = error.response?.data?.detail ?? error.response?.data?.message
    if (typeof detail === 'string') return detail
  }
  return error instanceof Error ? error.message : 'Unable to complete the request.'
}

export default function VendorOrders() {
  const { user } = useAuth()
  const location = useLocation()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const { selectedBranchId } = useBranchSelection()
  const pathname = location.pathname
  const dispatcher = pathname.startsWith('/dispatcher')
  const vendorAdmin = pathname.startsWith('/vendor')
  const [params, setParams] = useSearchParams()
  const [search, setSearch] = useState('')
  const [status, setStatus] = useState(routeFilters[location.pathname.split('/').pop() ?? ''] ?? '')
  const [startDate, setStartDate] = useState('')
  const [endDate, setEndDate] = useState('')
  const [page, setPage] = useState(1)
  const [editing, setEditing] = useState(false)
  const [toast, setToast] = useState<{ message: string; type: 'success' | 'error' } | null>(null)
  const routeKey = pathname.split('/').pop() ?? ''
  const data = useQuery({
    queryKey: ['vendor-orders', ...userQueryScope(user), search, status, startDate, endDate, (dispatcher || vendorAdmin) ? selectedBranchId : 'all'],
    meta: { branchId: (dispatcher || vendorAdmin) ? selectedBranchId || undefined : undefined },
    queryFn: async () => {
      const response = await apiClient.get<Order[]>('/orders/', {
        params: {
          ...(search ? { search } : {}),
          ...(status ? { status } : {}),
          ...(startDate ? { start_date: startDate } : {}),
          ...(endDate ? { end_date: endDate } : {}),
          ...((dispatcher || vendorAdmin) && selectedBranchId ? { branch_id: selectedBranchId } : {}),
        },
      })
      return response.data
    },
  })
  const selectedOrder = data.data?.find((order) => order.id === params.get('order')) ?? null
  const activity = useQuery({
    queryKey: ['order-activity', ...userQueryScope(user), selectedOrder?.id],
    meta: { branchId: (dispatcher || vendorAdmin) ? selectedBranchId || undefined : undefined },
    queryFn: async () => (await apiClient.get<Activity[]>(`/orders/${selectedOrder?.id}/activity/`)).data,
    enabled: Boolean(selectedOrder),
  })
  const update = useMutation({
    mutationFn: async (form: FormData) => {
      if (!selectedOrder) return
      return apiClient.patch(`/orders/${selectedOrder.id}/`, Object.fromEntries(form.entries()))
    },
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['vendor-orders'] })
      setEditing(false)
      setToast({ message: 'Order updated.', type: 'success' })
    },
    onError: (error) => {
      if ((dispatcher || vendorAdmin) && selectedBranchId && isAxiosError(error) && [403, 404].includes(error.response?.status ?? 0)) {
        notifyBranchAccessRevoked(selectedBranchId)
        setToast({ message: 'Branch access changed. Your available branches were refreshed.', type: 'error' })
        return
      }
      setToast({ message: message(error), type: 'error' })
    },
  })
  const action = useMutation({
    mutationFn: async (kind: 'cancel' | 'fulfil') => {
      if (!selectedOrder) return
      const suffix = kind === 'cancel' ? 'cancel' : 'send-for-fulfilment'
      return apiClient.post(`/orders/${selectedOrder.id}/${suffix}/`)
    },
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['vendor-orders'] })
      await queryClient.invalidateQueries({ queryKey: ['vendor-summary'] })
      setParams({})
      setToast({ message: 'Order action completed.', type: 'success' })
    },
    onError: (error) => {
      if ((dispatcher || vendorAdmin) && selectedBranchId && isAxiosError(error) && [403, 404].includes(error.response?.status ?? 0)) {
        notifyBranchAccessRevoked(selectedBranchId)
        setToast({ message: 'Branch access changed. Your available branches were refreshed.', type: 'error' })
        return
      }
      setToast({ message: message(error), type: 'error' })
    },
  })
  const orders = useMemo(() => data.data ?? [], [data.data])
  const pageSize = 10
  const currentPage = orders.slice((page - 1) * pageSize, page * pageSize)
  const title = dispatcher
    ? labels[routeKey] ?? (routeKey === 'orders' ? 'Vendor Orders' : 'Dispatch Orders')
    : pathname.endsWith('/history') ? 'Order History'
      : pathname.endsWith('/dispatch') ? 'Dispatch & Fulfilment' : 'Orders'

  function closeDetails() {
    setParams({})
    setEditing(false)
  }

  return <div className="mx-auto max-w-[1440px] space-y-6">
    <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between"><div><p className="text-sm font-semibold text-violet-700">{dispatcher ? 'Dispatch workspace' : 'Order operations'}</p><h1 className="mt-1 text-2xl font-bold text-[#21133D]">{title}</h1><p className="mt-1 text-sm text-slate-500">Vendor-scoped order records and lifecycle actions.</p></div>{!dispatcher && <Button onClick={() => navigate('/vendor/orders/new')}>Create order</Button>}</div>
    <Card className="p-4"><div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4"><label className="relative"><Search className="absolute left-3 top-3 h-4 w-4 text-slate-400" /><input value={search} onChange={(event) => { setSearch(event.target.value); setPage(1) }} placeholder="Order, Shopify ID or customer" className="h-10 w-full rounded-lg border border-violet-100 pl-9 pr-3 text-sm outline-none focus:border-violet-400" /></label><select aria-label="Filter by status" value={status} onChange={(event) => { setStatus(event.target.value); setPage(1) }} className="h-10 rounded-lg border border-violet-100 px-3 text-sm"><option value="">All statuses</option>{orderStatuses.map((value) => <option key={value} value={value}>{value.replaceAll('_', ' ')}</option>)}</select><label className="text-xs text-slate-500">From<input aria-label="Start date" type="date" value={startDate} onChange={(event) => setStartDate(event.target.value)} className="mt-1 block h-10 w-full rounded-lg border border-violet-100 px-3 text-sm" /></label><label className="text-xs text-slate-500">To<input aria-label="End date" type="date" value={endDate} onChange={(event) => setEndDate(event.target.value)} className="mt-1 block h-10 w-full rounded-lg border border-violet-100 px-3 text-sm" /></label></div></Card>
    {data.isLoading ? <LoadingPanel /> : data.isError ? <ErrorPanel message={message(data.error)} onRetry={() => data.refetch()} /> : orders.length === 0 ? <EmptyPanel title="No orders found" message="Orders matching your search and filters will appear here." /> : <Card className="overflow-hidden"><div className="overflow-x-auto"><table className="w-full min-w-[980px] text-left text-sm"><thead className="bg-[#F8F6FB] text-[10px] uppercase tracking-wide text-slate-500"><tr><th className="px-5 py-3">Easybox Order</th><th className="px-5 py-3">Shopify ID</th><th className="px-5 py-3">Customer</th><th className="px-5 py-3">Delivery Location</th><th className="px-5 py-3">Amount</th><th className="px-5 py-3">Status</th><th className="px-5 py-3">Assigned Rider</th><th className="px-5 py-3">Created</th><th className="px-5 py-3">Details</th></tr></thead><tbody className="divide-y divide-slate-100">{currentPage.map((order) => <tr key={order.id}><td className="px-5 py-4 font-semibold text-violet-800">{order.order_number}</td><td className="px-5 py-4">{order.external_order_id || '—'}</td><td className="px-5 py-4"><p className="font-medium">{order.customer_name}</p><p className="text-xs text-slate-500">{order.customer_phone}</p></td><td className="px-5 py-4">{order.delivery_area}</td><td className="px-5 py-4 font-semibold">KSh {Number(order.total_amount).toLocaleString()}</td><td className="px-5 py-4"><span className="rounded-full bg-slate-100 px-2.5 py-1 text-[10px] font-bold">{order.status.replaceAll('_', ' ')}</span></td><td className="px-5 py-4">{order.rider_name || 'Unassigned'}</td><td className="px-5 py-4 text-xs text-slate-500">{new Date(order.created_at).toLocaleString()}</td><td className="px-5 py-4"><Button variant="secondary" className="h-9 px-3" onClick={() => setParams({ order: order.id })}><Eye className="mr-2 h-4 w-4" />View</Button></td></tr>)}</tbody></table></div><div className="px-5"><Pagination page={page} pageSize={pageSize} total={orders.length} onPageChange={setPage} /></div></Card>}

    <Modal open={Boolean(selectedOrder)} title={selectedOrder?.order_number ?? 'Order details'} onClose={closeDetails} footer={selectedOrder ? <div className="flex flex-wrap justify-end gap-2">{selectedOrder.status !== 'CANCELLED' && !['DELIVERED', 'FAILED'].includes(selectedOrder.status) && <Button variant="secondary" onClick={() => action.mutate('cancel')} disabled={action.isPending}><XCircle className="mr-2 h-4 w-4" />Cancel</Button>}{['PENDING', 'CONFIRMED', 'PROCESSING'].includes(selectedOrder.status) && <Button variant="secondary" onClick={() => action.mutate('fulfil')} disabled={action.isPending}><Send className="mr-2 h-4 w-4" />Send for fulfilment</Button>}{!dispatcher && <Button onClick={() => setEditing((current) => !current)}><Pencil className="mr-2 h-4 w-4" />{editing ? 'Stop editing' : 'Edit details'}</Button>}{editing && <Button onClick={(event) => { const form = event.currentTarget.closest('[role=\"dialog\"]')?.querySelector('form'); if (form) update.mutate(new FormData(form)) }} disabled={update.isPending}>Save changes</Button>}</div> : null}>
      {selectedOrder && <div className="space-y-5">
        {editing ? <form className="grid gap-3 sm:grid-cols-2">{[
          ['customer_name', 'Customer name', selectedOrder.customer_name],
          ['customer_phone', 'Customer phone', selectedOrder.customer_phone],
          ['delivery_area', 'Delivery location', selectedOrder.delivery_area],
          ['total_amount', 'Customer payment (KSh)', selectedOrder.total_amount],
        ].map(([name, label, value]) => <label key={name} className="text-sm font-medium text-slate-700">{label}<input name={name} defaultValue={value} className="mt-1 h-10 w-full rounded-lg border border-slate-200 px-3" required /></label>)}<label className="text-sm font-medium text-slate-700 sm:col-span-2">Delivery address<textarea name="delivery_address" defaultValue={selectedOrder.delivery_address} className="mt-1 min-h-20 w-full rounded-lg border border-slate-200 p-3" required /></label><label className="text-sm font-medium text-slate-700 sm:col-span-2">Delivery instructions<textarea name="delivery_instructions" defaultValue={selectedOrder.delivery_instructions} className="mt-1 min-h-16 w-full rounded-lg border border-slate-200 p-3" /></label><label className="text-sm font-medium text-slate-700 sm:col-span-2">Order notes<textarea name="notes" defaultValue={selectedOrder.notes} className="mt-1 min-h-16 w-full rounded-lg border border-slate-200 p-3" /></label></form> : <div className="grid gap-4 sm:grid-cols-2"><div><p className="text-xs font-semibold uppercase text-slate-400">Customer</p><p className="mt-1 font-semibold">{selectedOrder.customer_name}</p><p className="text-sm text-slate-600">{selectedOrder.customer_phone}</p><p className="text-sm text-slate-600">{selectedOrder.customer_email || 'No email recorded'}</p></div><div><p className="text-xs font-semibold uppercase text-slate-400">Delivery</p><p className="mt-1 font-semibold">{selectedOrder.delivery_address}</p><p className="text-sm text-slate-600">{selectedOrder.delivery_area}</p><p className="mt-1 text-xs text-slate-500">{selectedOrder.delivery_instructions || 'No delivery instructions'}</p></div><div><p className="text-xs font-semibold uppercase text-slate-400">Payment</p><p className="mt-1 font-semibold">KSh {Number(selectedOrder.total_amount).toLocaleString()}</p><p className="text-sm text-slate-600">{selectedOrder.payment_method} · {selectedOrder.payment_status}</p></div><div><p className="text-xs font-semibold uppercase text-slate-400">Delivery progress</p><p className="mt-1 font-semibold">{selectedOrder.status.replaceAll('_', ' ')}</p><p className="text-sm text-slate-600">Rider: {selectedOrder.rider_name || 'Unassigned'}</p></div></div>}
        <section><h3 className="text-sm font-bold text-slate-800">Order activity</h3>{activity.isLoading ? <p className="mt-2 text-sm text-slate-500">Loading activity…</p> : activity.isError ? <ErrorPanel message={message(activity.error)} onRetry={() => activity.refetch()} /> : activity.data?.length ? <div className="mt-2 max-h-40 space-y-2 overflow-auto">{activity.data.map((event) => <div key={event.id} className="flex justify-between gap-3 rounded-lg bg-slate-50 p-3 text-xs"><span><strong>{event.action.replaceAll('_', ' ')}</strong> · {event.actor || 'System'}</span><time className="shrink-0 text-slate-500">{new Date(event.created_at).toLocaleString()}</time></div>)}</div> : <p className="mt-2 text-sm text-slate-500">No activity has been recorded.</p>}</section>
      </div>}
    </Modal>
    {toast && <Toast {...toast} onClose={() => setToast(null)} />}
  </div>
}
