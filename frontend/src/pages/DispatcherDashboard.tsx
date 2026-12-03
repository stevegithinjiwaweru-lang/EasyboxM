import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { isAxiosError } from 'axios'
import { AlertTriangle, ArrowRight, CheckCircle2, Clock3, Package, Send, Truck } from 'lucide-react'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { MetricCard } from '../components/ui/MetricCard'
import { EmptyPanel, ErrorPanel, LoadingPanel } from '../components/ui/StatePanel'
import { apiClient } from '../lib/apiClient'
import type { ApiErrorResponse } from '../types/api'
import { useAuth } from '../auth/useAuth'
import { useVendorBranding } from '../lib/tenant'
import { useBranchSelection } from '../auth/BranchContext'
import { userQueryScope } from '../auth/queryScope'

type Summary = {
  vendor: { business_name: string }
  total_orders: number
  pending_dispatch: number
  out_for_delivery: number
  delivered: number
  failed: number
  delivery_progress: { dispatched: number; on_the_way: number; pending: number }
  recent_orders: { id: string; order_number: string; customer_name: string; delivery_area: string; status: string; created_at: string }[]
}

function message(error: unknown) {
  if (isAxiosError<ApiErrorResponse>(error) && typeof error.response?.data?.detail === 'string') return error.response.data.detail
  return error instanceof Error ? error.message : 'Unable to load dispatch queue.'
}

const cards = [
  { key: 'total_orders', label: 'New Orders', icon: Package, route: '/dispatcher/orders/new', color: 'bg-violet-50 text-violet-800' },
  { key: 'pending_dispatch', label: 'Processing / Ready', icon: Clock3, route: '/dispatcher/orders/processing', color: 'bg-amber-50 text-amber-800' },
  { key: 'out_for_delivery', label: 'Out for Delivery', icon: Truck, route: '/dispatcher/orders/out', color: 'bg-sky-50 text-sky-800' },
  { key: 'delivered', label: 'Delivered', icon: CheckCircle2, route: '/dispatcher/orders/completed', color: 'bg-emerald-50 text-emerald-800' },
  { key: 'failed', label: 'Failed', icon: AlertTriangle, route: '/dispatcher/orders/failed', color: 'bg-rose-50 text-rose-800' },
] as const

export default function DispatcherDashboard() {
  const { user } = useAuth()
  const { data: branding } = useVendorBranding()
  const { selectedBranchId } = useBranchSelection()
  const query = useQuery({
    queryKey: ['vendor-summary', ...userQueryScope(user), selectedBranchId],
    meta: { branchId: selectedBranchId || undefined },
    queryFn: async () => (await apiClient.get<Summary>('/orders/vendor-summary/', { params: selectedBranchId ? { branch_id: selectedBranchId } : {} })).data,
  })
  const data = query.data
  const vendorName = data?.vendor.business_name ?? branding?.business_name ?? user?.vendor?.business_name ?? 'vendor'

  return <div className="mx-auto max-w-[1440px] space-y-7"><div className="rounded-2xl bg-[#21133D] p-5 text-white shadow-[0_14px_34px_rgba(33,19,61,.14)] sm:p-7"><p className="text-xs font-black uppercase tracking-[0.2em] text-[#FF4AAE]">Dispatch control centre</p><h1 className="mt-2 text-2xl font-black sm:text-3xl">Welcome, {user?.first_name || 'team'}!</h1><p className="mt-2 text-sm text-violet-100">Prioritized dispatch activity for {vendorName}.</p></div>
    {query.isLoading ? <LoadingPanel message="Loading dispatch queue…" /> : query.isError ? <ErrorPanel message={message(query.error)} onRetry={() => query.refetch()} /> : data ? <>
      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">{cards.map(({ key, label, icon: Icon, route }) => <Link key={key} to={route}><MetricCard label={label} value={data[key].toLocaleString()} icon={Icon} tone={key === 'failed' ? 'red' : key === 'delivered' ? 'green' : key === 'out_for_delivery' ? 'blue' : key === 'pending_dispatch' ? 'amber' : 'purple'} /></Link>)}</section>
      <section className="grid gap-5 lg:grid-cols-[1.4fr_1fr]"><Card className="p-5"><div className="flex items-center justify-between"><div><h2 className="font-bold text-[#21133D]">Priority order queue</h2><p className="mt-1 text-xs text-slate-500">Orders needing the next operational action</p></div><Link to="/dispatcher/orders/queue" className="text-xs font-semibold text-violet-700">Open queue <ArrowRight className="inline h-3.5 w-3.5" /></Link></div>{data.recent_orders.filter((order) => ['PENDING', 'CONFIRMED', 'PROCESSING', 'READY_FOR_PICKUP'].includes(order.status)).length ? <div className="mt-4 space-y-2">{data.recent_orders.filter((order) => ['PENDING', 'CONFIRMED', 'PROCESSING', 'READY_FOR_PICKUP'].includes(order.status)).slice(0, 7).map((order) => <div key={order.id} className={`flex flex-col gap-2 rounded-lg border p-3 sm:flex-row sm:items-center ${order.status === 'PENDING' ? 'border-amber-200 bg-amber-50/60' : 'border-slate-100 bg-slate-50'}`}><div className="min-w-0 flex-1"><p className="text-sm font-bold text-slate-800">{order.order_number} · {order.customer_name}</p><p className="text-xs text-slate-500">{order.delivery_area} · {new Date(order.created_at).toLocaleString()}</p></div><span className="w-fit rounded-full bg-white px-2.5 py-1 text-[10px] font-bold text-slate-700">{order.status.replaceAll('_', ' ')}</span><Link to={`/dispatcher/orders/history?order=${order.id}`}><Button variant="secondary" className="h-8 px-3 text-xs">Review</Button></Link></div>)}</div> : <div className="mt-4"><EmptyPanel title="Queue is clear" message="No new or unassigned orders need attention." /></div>}</Card>
        <Card className="p-5"><h2 className="font-bold text-[#21133D]">Dispatch flow</h2><p className="mt-1 text-xs text-slate-500">Current order lifecycle snapshot</p>        <div className="mt-4 space-y-3">{[
          { label: 'Ready for dispatch', count: data.delivery_progress.pending, route: '/dispatcher/orders/ready', Icon: Send },
          { label: 'Out with riders', count: data.delivery_progress.on_the_way, route: '/dispatcher/orders/out', Icon: Truck },
          { label: 'Delivered', count: data.delivered, route: '/dispatcher/orders/completed', Icon: CheckCircle2 },
        ].map(({ label, count, route, Icon }) => <Link key={label} to={route} className="flex items-center gap-3 rounded-lg bg-[#F8F6FB] p-3"><span className="grid h-9 w-9 place-items-center rounded-lg bg-white text-violet-700"><Icon className="h-4 w-4" /></span><span className="flex-1 text-sm font-medium text-slate-700">{label}</span><strong className="text-lg text-[#21133D]">{count}</strong></Link>)}</div></Card></section>
    </> : <EmptyPanel />}
  </div>
}
