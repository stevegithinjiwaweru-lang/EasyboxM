import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { isAxiosError } from 'axios'
import {
  Activity,
  ArrowUpRight,
  CalendarDays,
  CheckCircle2,
  Clock3,
  Package,
  Search,
  Truck,
  XCircle,
} from 'lucide-react'
import {
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { useAuth } from '../auth/useAuth'
import { userQueryScope } from '../auth/queryScope'
import { Card } from '../components/ui/Card'
import { MetricCard } from '../components/ui/MetricCard'
import { EmptyPanel, ErrorPanel, LoadingPanel } from '../components/ui/StatePanel'
import { Pagination } from '../components/ui/Pagination'
import { apiClient } from '../lib/apiClient'
import { useVendorBranding } from '../lib/tenant'
import { useBranchSelection } from '../auth/BranchContext'
import type { ApiErrorResponse } from '../types/api'

type DashboardOrder = {
  id: string
  order_number: string
  external_order_id: string
  customer_name: string
  delivery_area: string
  total_amount: string
  status: string
  rider_name?: string | null
  created_at: string
}

type VendorSummary = {
  vendor: { id: string; business_name: string; status: string }
  total_orders: number
  pending_dispatch: number
  out_for_delivery: number
  delivered: number
  failed: number
  success_rate: number | null
  source_breakdown: { source: string; count: number }[]
  daily_performance: { date: string; total_orders: number; delivered_orders: number; failed_orders: number }[]
  delivery_progress: { dispatched: number; on_the_way: number; pending: number }
  active_riders: { id: string; name: string; status: string; assigned_orders: number }[]
  recent_orders: DashboardOrder[]
}

function message(error: unknown) {
  if (isAxiosError<ApiErrorResponse>(error)) {
    const detail = error.response?.data?.detail ?? error.response?.data?.message
    if (typeof detail === 'string') return detail
  }
  return error instanceof Error ? error.message : 'Unable to load vendor operations.'
}

const statusClass: Record<string, string> = {
  PENDING: 'bg-amber-50 text-amber-800',
  CONFIRMED: 'bg-blue-50 text-blue-800',
  PROCESSING: 'bg-violet-50 text-violet-800',
  READY_FOR_PICKUP: 'bg-indigo-50 text-indigo-800',
  ASSIGNED: 'bg-cyan-50 text-cyan-800',
  PICKED_UP: 'bg-cyan-50 text-cyan-800',
  IN_TRANSIT: 'bg-sky-50 text-sky-800',
  DELIVERED: 'bg-emerald-50 text-emerald-800',
  FAILED: 'bg-rose-50 text-rose-800',
  CANCELLED: 'bg-slate-100 text-slate-600',
}

export default function VendorDashboard() {
  const { user } = useAuth()
  const { selectedBranchId } = useBranchSelection()
  const branding = useVendorBranding()
  const [startDate, setStartDate] = useState('')
  const [endDate, setEndDate] = useState('')
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [page, setPage] = useState(1)
  const summary = useQuery({
    queryKey: ['vendor-summary', ...userQueryScope(user), selectedBranchId, startDate, endDate],
    meta: { branchId: selectedBranchId || undefined },
    queryFn: async () => {
      const response = await apiClient.get<VendorSummary>('/orders/vendor-summary/', {
        params: {
          ...(startDate ? { start_date: startDate } : {}),
          ...(endDate ? { end_date: endDate } : {}),
          ...(selectedBranchId ? { branch_id: selectedBranchId } : {}),
        },
      })
      return response.data
    },
  })

  const rows = useMemo(() => {
    const term = search.trim().toLowerCase()
    return (summary.data?.recent_orders ?? []).filter((order) => {
      const matchesTerm = !term || [
        order.order_number,
        order.external_order_id,
        order.customer_name,
        order.delivery_area,
      ].some((value) => value?.toLowerCase().includes(term))
      return matchesTerm && (!statusFilter || order.status === statusFilter)
    })
  }, [summary.data?.recent_orders, search, statusFilter])

  const data = summary.data
  const brandName = data?.vendor.business_name ?? branding.data?.business_name ?? user?.vendor?.business_name ?? 'Vendor'
  const successCount = data?.delivered ?? 0
  const failedCount = data?.failed ?? 0
  const successData = successCount + failedCount
    ? [{ name: 'Delivered', value: successCount, color: '#16A777' }, { name: 'Failed', value: failedCount, color: '#F05270' }]
    : []
  const operationsMessage = data?.success_rate === null || data?.success_rate === undefined
    ? 'Delivery statistics will appear once deliveries are completed.'
    : data.success_rate >= 90
      ? `${data.success_rate}% of completed deliveries in this period were successful.`
      : `${data.success_rate}% delivery success rate in this period. Review failed deliveries to identify follow-up actions.`

  return <div className="mx-auto max-w-[1500px] space-y-7">
    <section className="relative isolate overflow-hidden rounded-2xl bg-[#21133D] p-5 text-white shadow-[0_14px_34px_rgba(33,19,61,.14)] sm:p-7 xl:flex xl:items-end xl:justify-between">
      <img src="/brand/easybox-delivery.png" alt="Easybox delivery in progress" loading="lazy" className="absolute inset-y-0 right-0 -z-10 h-full w-1/2 object-cover object-center opacity-35" /><div className="absolute inset-0 -z-10 bg-gradient-to-r from-[#21133D] via-[#21133D]/95 to-[#21133D]/25" />
      <div><p className="text-xs font-black uppercase tracking-[0.2em] text-[#FF4AAE]">Vendor operations</p><h1 className="mt-2 text-2xl font-black tracking-tight sm:text-3xl">Welcome back, {user?.first_name || 'team'}!</h1><p className="mt-2 text-sm text-violet-100">Here’s what’s happening with {brandName} deliveries.</p></div>
      <div className="flex flex-wrap items-end gap-3"><label className="text-xs font-semibold text-slate-500">From<input aria-label="Start date" type="date" value={startDate} onChange={(event) => setStartDate(event.target.value)} className="mt-1 block h-10 rounded-lg border border-violet-100 bg-white px-3 text-sm text-slate-700" /></label><label className="text-xs font-semibold text-slate-500">To<input aria-label="End date" type="date" value={endDate} onChange={(event) => setEndDate(event.target.value)} className="mt-1 block h-10 rounded-lg border border-violet-100 bg-white px-3 text-sm text-slate-700" /></label><span className="flex h-10 items-center gap-2 rounded-lg bg-white px-3 text-xs font-medium text-slate-600"><CalendarDays className="h-4 w-4 text-violet-600" />{new Date().toLocaleDateString()}</span></div>
    </section>

    {summary.isLoading ? <LoadingPanel message="Loading vendor operations…" /> : summary.isError ? <ErrorPanel message={message(summary.error)} onRetry={() => summary.refetch()} /> : data ? <>
      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
        <MetricCard label="Total orders" value={data.total_orders.toLocaleString()} caption="Orders in selected period" icon={Package} tone="purple" />
        <MetricCard label="Pending dispatch" value={data.pending_dispatch.toLocaleString()} caption="Awaiting fulfilment or pickup" icon={Clock3} tone="amber" />
        <MetricCard label="Out for delivery" value={data.out_for_delivery.toLocaleString()} caption="Assigned, picked up or in transit" icon={Truck} tone="blue" />
        <MetricCard label="Delivered" value={data.delivered.toLocaleString()} caption="Completed successfully" icon={CheckCircle2} tone="green" />
        <MetricCard label="Failed" value={data.failed.toLocaleString()} caption="Failed delivery outcomes" icon={XCircle} tone="red" />
      </section>

      <section className="grid gap-5 xl:grid-cols-[minmax(0,1.7fr)_minmax(300px,1fr)]">
        <Card className="p-5 sm:p-6"><div className="flex items-start justify-between"><div><h2 className="font-bold text-[#21133D]">Order performance</h2><p className="mt-1 text-xs text-slate-500">Orders recorded by day in the selected period</p></div><Activity className="h-5 w-5 text-violet-600" /></div>
          {data.daily_performance.length ? <div className="mt-5 h-64"><ResponsiveContainer width="100%" height="100%"><LineChart data={data.daily_performance} margin={{ left: -20, right: 10, top: 10 }}><XAxis dataKey="date" tick={{ fontSize: 10 }} tickFormatter={(value: string) => value.slice(5)} /><YAxis allowDecimals={false} tick={{ fontSize: 10 }} /><Tooltip /><Line type="monotone" dataKey="total_orders" name="Total orders" stroke="#6D42A6" strokeWidth={2.5} dot={false} /><Line type="monotone" dataKey="delivered_orders" name="Delivered" stroke="#16A777" strokeWidth={2.5} dot={false} /><Line type="monotone" dataKey="failed_orders" name="Failed" stroke="#F05270" strokeWidth={2.5} dot={false} /></LineChart></ResponsiveContainer></div> : <EmptyPanel title="No order activity" message="There are no orders in this reporting period." />}
          <div className="mt-4 flex flex-wrap gap-4 text-xs text-slate-600"><span className="flex items-center gap-2"><i className="h-2 w-2 rounded-full bg-violet-700" />Total orders</span><span className="flex items-center gap-2"><i className="h-2 w-2 rounded-full bg-emerald-600" />Delivered</span><span className="flex items-center gap-2"><i className="h-2 w-2 rounded-full bg-rose-500" />Failed</span></div>
        </Card>
        <Card className="p-5 sm:p-6"><h2 className="font-bold text-[#21133D]">Delivery success rate</h2><p className="mt-1 text-xs text-slate-500">Based on completed deliveries in period</p>
          {successData.length ? <div className="relative mt-2 h-52"><ResponsiveContainer width="100%" height="100%"><PieChart><Pie data={successData} dataKey="value" innerRadius={58} outerRadius={82} paddingAngle={3} stroke="none">{successData.map((item) => <Cell key={item.name} fill={item.color} />)}</Pie><Tooltip /></PieChart></ResponsiveContainer><div className="pointer-events-none absolute inset-0 grid place-items-center"><div className="text-center"><p className="text-2xl font-bold text-[#21133D]">{data.success_rate ?? 0}%</p><p className="text-[10px] text-slate-500">Success</p></div></div></div> : <div className="grid h-52 place-items-center text-center"><div><div className="mx-auto grid h-20 w-20 place-items-center rounded-full border-8 border-violet-50"><span className="text-2xl font-bold text-slate-300">—</span></div><p className="mt-3 text-sm text-slate-500">No completed deliveries yet</p></div></div>}
          <div className="flex justify-center gap-5 text-xs text-slate-600"><span className="flex items-center gap-2"><i className="h-2 w-2 rounded-full bg-emerald-600" />Delivered {successCount}</span><span className="flex items-center gap-2"><i className="h-2 w-2 rounded-full bg-rose-500" />Failed {failedCount}</span></div>
        </Card>
      </section>

      <section className="grid gap-5 xl:grid-cols-[minmax(0,1.3fr)_minmax(300px,1fr)]">
        <Card className="p-5 sm:p-6"><h2 className="font-bold text-[#21133D]">Delivery progress</h2><p className="mt-1 text-xs text-slate-500">Live orders by current lifecycle stage</p><div className="mt-5 grid gap-3 sm:grid-cols-3">{[['Orders Dispatched', data.delivery_progress.dispatched, 'bg-violet-50 text-violet-800'], ['Orders On the Way', data.delivery_progress.on_the_way, 'bg-sky-50 text-sky-800'], ['Deliveries Pending', data.delivery_progress.pending, 'bg-amber-50 text-amber-800']].map(([label, count, tone]) => <div key={String(label)} className={`rounded-xl p-4 ${tone}`}><p className="text-xs font-semibold">{label}</p><p className="mt-2 text-2xl font-bold">{count}</p></div>)}</div></Card>
        <Card className="p-5 sm:p-6"><div className="flex items-start justify-between"><div><h2 className="font-bold text-[#21133D]">Active riders</h2><p className="mt-1 text-xs text-slate-500">Riders currently handling your orders</p></div><Link to="/vendor/riders" className="text-xs font-semibold text-violet-700 hover:underline">View activity</Link></div>
          {data.active_riders.length ? <div className="mt-4 space-y-3">{data.active_riders.slice(0, 5).map((rider) => <div key={rider.id} className="flex items-center gap-3 rounded-lg bg-[#F8F6FB] p-3"><span className="grid h-9 w-9 place-items-center rounded-full bg-violet-100 text-violet-700"><Truck className="h-4 w-4" /></span><div className="min-w-0 flex-1"><p className="truncate text-sm font-semibold text-slate-800">{rider.name}</p><p className="text-xs text-slate-500">{rider.assigned_orders} assigned order{rider.assigned_orders === 1 ? '' : 's'}</p></div><span className="rounded-full bg-emerald-50 px-2 py-1 text-[10px] font-bold text-emerald-700">{rider.status}</span></div>)}</div> : <div className="mt-4 rounded-lg border border-dashed border-violet-100 p-6 text-center text-sm text-slate-500">No riders are currently assigned to active deliveries.</div>}
        </Card>
      </section>

      <Card className="overflow-hidden"><div className="flex flex-col gap-3 border-b border-violet-100 p-4 sm:flex-row sm:items-center sm:justify-between sm:p-5"><div><h2 className="font-bold text-[#21133D]">Recent orders</h2><p className="mt-1 text-xs text-slate-500">Latest orders for {brandName}</p></div><Link to="/vendor/orders" className="flex items-center gap-1 text-xs font-semibold text-violet-700 hover:underline">View all orders <ArrowUpRight className="h-3.5 w-3.5" /></Link></div>
        <div className="grid gap-3 p-4 sm:grid-cols-[1fr_180px]"><label className="relative"><Search className="absolute left-3 top-3 h-4 w-4 text-slate-400" /><input value={search} onChange={(event) => { setSearch(event.target.value); setPage(1) }} placeholder="Search order, Shopify ID or customer" className="h-10 w-full rounded-lg border border-violet-100 pl-9 pr-3 text-sm outline-none focus:border-violet-400" /></label><select aria-label="Filter by status" value={statusFilter} onChange={(event) => { setStatusFilter(event.target.value); setPage(1) }} className="h-10 rounded-lg border border-violet-100 px-3 text-sm"><option value="">All statuses</option>{['PENDING', 'PROCESSING', 'READY_FOR_PICKUP', 'IN_TRANSIT', 'DELIVERED', 'FAILED'].map((status) => <option key={status} value={status}>{status.replaceAll('_', ' ')}</option>)}</select></div>
        {rows.length ? <><div className="overflow-x-auto"><table className="w-full min-w-[980px] text-left text-sm"><thead className="bg-[#F8F6FB] text-[10px] uppercase tracking-wide text-slate-500"><tr><th className="px-5 py-3">Easybox Order</th><th className="px-5 py-3">Shopify ID</th><th className="px-5 py-3">Customer</th><th className="px-5 py-3">Delivery Location</th><th className="px-5 py-3">Amount</th><th className="px-5 py-3">Status</th><th className="px-5 py-3">Rider</th><th className="px-5 py-3">Created</th></tr></thead><tbody className="divide-y divide-slate-100">{rows.slice((page - 1) * 5, page * 5).map((order) => <tr key={order.id}><td className="px-5 py-4"><Link to={`/vendor/orders?order=${order.id}`} className="font-semibold text-violet-800 hover:underline">{order.order_number}</Link></td><td className="px-5 py-4 text-slate-600">{order.external_order_id || '—'}</td><td className="px-5 py-4 font-medium">{order.customer_name}</td><td className="px-5 py-4">{order.delivery_area}</td><td className="px-5 py-4 font-semibold">KSh {Number(order.total_amount).toLocaleString()}</td><td className="px-5 py-4"><span className={`rounded-full px-2.5 py-1 text-[10px] font-bold ${statusClass[order.status] ?? 'bg-slate-100 text-slate-700'}`}>{order.status.replaceAll('_', ' ')}</span></td><td className="px-5 py-4">{order.rider_name || 'Unassigned'}</td><td className="px-5 py-4 text-xs text-slate-500">{new Date(order.created_at).toLocaleDateString()}</td></tr>)}</tbody></table></div><div className="px-5"><Pagination page={page} pageSize={5} total={rows.length} onPageChange={setPage} /></div></> : <div className="p-5">{data.recent_orders.length ? <EmptyPanel title="No matching orders" message="Adjust your search or status filter." /> : <EmptyPanel title="No orders yet" message="Orders created by your team will appear here." />}</div>}
      </Card>

      <Card className="overflow-hidden border-0 bg-gradient-to-r from-[#342054] via-[#4D3174] to-[#7351A0] text-white shadow-[0_10px_30px_rgba(47,32,78,0.15)]"><div className="flex flex-col gap-4 p-5 sm:flex-row sm:items-center sm:justify-between sm:p-7"><div className="flex items-start gap-4"><span className="grid h-12 w-12 shrink-0 place-items-center rounded-xl bg-white/10"><Truck className="h-6 w-6 text-violet-100" /></span><div><p className="text-xs font-semibold uppercase tracking-[0.18em] text-violet-200">Easybox operations</p><h2 className="mt-1 text-lg font-bold">Operations on track</h2><p className="mt-1 max-w-2xl text-sm text-violet-100">{operationsMessage}</p></div></div><div className="flex items-center gap-2 rounded-xl bg-white/10 px-4 py-3"><Activity className="h-4 w-4 text-emerald-300" /><span className="text-xs font-semibold">{data.success_rate === null ? 'Awaiting delivery data' : `${data.success_rate}% delivery success`}</span></div></div></Card>
    </> : <EmptyPanel title="Vendor data unavailable" message="No operational summary is available for this vendor." />}
  </div>
}
