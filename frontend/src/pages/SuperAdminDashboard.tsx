import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import {
  Activity,
  AlertCircle,
  CalendarDays,
  CheckCircle2,
  Clock3,
  Package,
  Radio,
  Search,
  Store,
  Truck,
  UsersRound,
  XCircle,
} from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { isAxiosError } from 'axios'
import { useAuth } from '../auth/useAuth'
import { Card } from '../components/ui/Card'
import { apiClient } from '../lib/apiClient'
import type { ApiErrorResponse } from '../types/api'

type ManagementSummary = {
  total_orders: number
  pending_orders: number
  pending_dispatch_orders: number
  processing_orders: number
  dispatched_orders: number
  delivered_orders: number
  failed_orders: number
  cancelled_orders: number
  total_vendors: number
  active_vendors: number
  pending_vendors: number
  suspended_vendors: number
  total_riders: number
  active_riders: number
  inactive_riders: number
  vendor_performance: VendorPerformance[]
  daily_performance: DailyPerformance[]
  rider_performance: RiderPerformance[]
  operations_health: {
    unassigned_ready_orders: number
    in_progress_deliveries: number
    status: 'operational' | 'attention'
  }
}

type VendorPerformance = {
  vendor_id: string
  vendor_name: string
  total_orders: number
  delivered_orders: number
  failed_orders: number
  success_rate: number | null
}

type DailyPerformance = {
  date: string
  delivered_orders: number
  failed_orders: number
  total_deliveries: number
  success_rate: number
}

type RiderPerformance = {
  rider_id: string
  rider_name: string
  is_active: boolean
  assigned_orders: number
  completed_deliveries: number
  current_delivery_progress: {
    order_number: string
    status: string
    status_label: string
  } | null
  vendor_activity: {
    vendor_id: string
    vendor_name: string
    assigned_orders: number
  }[]
}

const orderStatuses = [
  { key: 'pending_orders', label: 'Pending', color: '#EC008C' },
  { key: 'processing_orders', label: 'Processing', color: '#8B5CF6' },
  { key: 'dispatched_orders', label: 'Out for delivery', color: '#3B82F6' },
  { key: 'delivered_orders', label: 'Delivered', color: '#10B981' },
  { key: 'failed_orders', label: 'Failed deliveries', color: '#EF4444' },
  { key: 'cancelled_orders', label: 'Cancelled', color: '#9CA3AF' },
] as const

const orderCards = [
  { key: 'total_orders', label: 'Total orders', icon: Package, tone: 'bg-fuchsia-50 text-fuchsia-700' },
  { key: 'pending_dispatch_orders', label: 'Pending dispatch', icon: Clock3, tone: 'bg-amber-50 text-amber-700' },
  { key: 'dispatched_orders', label: 'Out for delivery', icon: Truck, tone: 'bg-blue-50 text-blue-700' },
  { key: 'delivered_orders', label: 'Delivered', icon: CheckCircle2, tone: 'bg-emerald-50 text-emerald-700' },
  { key: 'failed_orders', label: 'Failed deliveries', icon: XCircle, tone: 'bg-rose-50 text-rose-700' },
] as const

const managementCards = [
  { key: 'total_vendors', label: 'Total vendors', icon: Store, tone: 'bg-slate-100 text-slate-700' },
  { key: 'active_vendors', label: 'Active vendors', icon: Store, tone: 'bg-emerald-50 text-emerald-700' },
  { key: 'pending_vendors', label: 'Pending vendors', icon: Clock3, tone: 'bg-amber-50 text-amber-700' },
  { key: 'suspended_vendors', label: 'Suspended vendors', icon: AlertCircle, tone: 'bg-rose-50 text-rose-700' },
  { key: 'total_riders', label: 'Total riders', icon: UsersRound, tone: 'bg-slate-100 text-slate-700' },
  { key: 'active_riders', label: 'Active riders', icon: UsersRound, tone: 'bg-emerald-50 text-emerald-700' },
  { key: 'inactive_riders', label: 'Inactive riders', icon: UsersRound, tone: 'bg-amber-50 text-amber-700' },
] as const

function useManagementSummary(startDate: string, endDate: string) {
  return useQuery({
    queryKey: ['management-summary', startDate, endDate],
    queryFn: async () => {
      const path = '/orders/management-summary/'
      const params = {
        ...(startDate ? { start_date: startDate } : {}),
        ...(endDate ? { end_date: endDate } : {}),
      }
      const response = Object.keys(params).length
        ? await apiClient.get<ManagementSummary>(path, { params })
        : await apiClient.get<ManagementSummary>(path)
      return response.data
    },
  })
}

function formatNumber(value: number) {
  return new Intl.NumberFormat().format(value)
}

function requestErrorMessage(error: unknown) {
  if (isAxiosError<ApiErrorResponse>(error)) {
    const detail = error.response?.data?.detail ?? error.response?.data?.message
    if (typeof detail === 'string') return detail
  }
  if (error instanceof Error && error.message) return error.message
  return 'Unable to load management statistics. Please try again.'
}

function MetricCard({
  label,
  value,
  icon: Icon,
  tone,
}: {
  label: string
  value: number
  icon: typeof Package
  tone: string
}) {
  return (
    <Card className="group relative overflow-hidden p-5 transition duration-200 hover:-translate-y-0.5 hover:shadow-[0_14px_34px_rgba(33,19,61,0.10)] sm:p-6">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-black uppercase tracking-[0.12em] text-slate-500">{label}</p>
          <p className="mt-3 text-3xl font-black tracking-tight text-[#21133D]">{formatNumber(value)}</p>
        </div>
        <span className={`grid h-11 w-11 shrink-0 place-items-center rounded-2xl ${tone}`}>
          <Icon className="h-5 w-5" aria-hidden="true" />
        </span>
      </div>
    </Card>
  )
}

function ChartEmptyState({ message }: { message: string }) {
  return (
    <div className="grid h-full min-h-52 place-items-center rounded-xl border border-dashed border-slate-200 px-5 text-center text-sm text-slate-500">
      {message}
    </div>
  )
}

function SuperAdminDashboard() {
  const { user } = useAuth()
  const [search, setSearch] = useState('')
  const [startDate, setStartDate] = useState('')
  const [endDate, setEndDate] = useState('')
  const { data, error, isError, isLoading, isFetching, refetch } = useManagementSummary(startDate, endDate)

  const searchTerm = search.trim().toLowerCase()
  const matches = (label: string) => !searchTerm || label.toLowerCase().includes(searchTerm)
  const visibleOrderCards = orderCards.filter(({ label }) => matches(label))
  const visibleManagementCards = managementCards.filter(({ label }) => matches(label))
  const hasVisibleContent = visibleOrderCards.length > 0
    || visibleManagementCards.length > 0
    || matches('delivery performance')
    || matches('order distribution')
    || matches('vendor distribution')
    || matches('vendor performance')
    || matches('active riders')
    || matches('operations health')

  const allCountsZero = data
    && data.total_orders === 0
    && data.total_vendors === 0
    && data.total_riders === 0
  const orderChartData = orderStatuses.map(({ key, label }) => ({
    label,
    count: data?.[key] ?? 0,
  }))
  const vendorChartData = (data?.vendor_performance ?? []).map((vendor, index) => ({
    ...vendor,
    color: ['#EC008C', '#8B5CF6', '#3B82F6', '#10B981', '#F59E0B', '#EF4444'][index % 6],
  }))
  const hasOrderData = orderChartData.some(({ count }) => count > 0)
  const hasVendorData = vendorChartData.some(({ total_orders }) => total_orders > 0)
  const hasPerformanceData = (data?.daily_performance ?? []).length > 0

  return (
    <div className="mx-auto max-w-[1440px] space-y-7">
      <section className="flex flex-col justify-between gap-5 xl:flex-row xl:items-end">
        <div>
          <p className="text-xs font-black uppercase tracking-[0.2em] text-[#EC008C]">Network control tower</p>
          <h1 className="mt-2 text-3xl font-black tracking-tight text-[#21133D] sm:text-4xl">
            Welcome back{user?.first_name ? `, ${user.first_name}` : ''}
          </h1>
          <p className="mt-2 text-sm text-slate-500">
            A clear view of orders, vendors, and delivery operations across Easybox.
          </p>
        </div>
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
          <label className="relative block min-w-0 flex-1 sm:w-72 sm:flex-none">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden="true" />
            <input
              type="search"
              aria-label="Search dashboard metrics"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Search dashboard metrics"
              className="h-11 w-full rounded-xl border border-slate-200 bg-white pl-10 pr-4 text-sm text-slate-700 shadow-sm outline-none placeholder:text-slate-400 focus:border-fuchsia-300 focus:ring-4 focus:ring-fuchsia-50"
            />
          </label>
          <div className="flex flex-wrap items-center gap-2 rounded-xl border border-slate-200 bg-white p-2 shadow-sm">
            <CalendarDays className="ml-1 h-4 w-4 text-slate-500" aria-hidden="true" />
            <label className="sr-only" htmlFor="dashboard-start-date">Start date</label>
            <input
              id="dashboard-start-date"
              type="date"
              aria-label="Start date"
              value={startDate}
              max={endDate || undefined}
              onChange={(event) => setStartDate(event.target.value)}
              className="h-8 min-w-0 rounded-md border-0 bg-transparent px-1 text-xs text-slate-700 outline-none focus:ring-2 focus:ring-fuchsia-200"
            />
            <span className="text-xs text-slate-400">to</span>
            <label className="sr-only" htmlFor="dashboard-end-date">End date</label>
            <input
              id="dashboard-end-date"
              type="date"
              aria-label="End date"
              value={endDate}
              min={startDate || undefined}
              onChange={(event) => setEndDate(event.target.value)}
              className="h-8 min-w-0 rounded-md border-0 bg-transparent px-1 text-xs text-slate-700 outline-none focus:ring-2 focus:ring-fuchsia-200"
            />
            {(startDate || endDate) && (
              <button
                type="button"
                onClick={() => {
                  setStartDate('')
                  setEndDate('')
                }}
                className="rounded-md px-2 py-1 text-xs font-semibold text-fuchsia-700 hover:bg-fuchsia-50"
              >
                Clear
              </button>
            )}
          </div>
        </div>
      </section>

      {isLoading && (
        <div role="status" aria-label="Loading dashboard" className="space-y-7">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-5">
            {orderCards.map(({ key }) => <div key={key} className="h-28 animate-pulse rounded-xl bg-slate-200" />)}
          </div>
          <div className="h-72 animate-pulse rounded-xl bg-slate-200" />
        </div>
      )}

      {isError && (
        <Card className="flex flex-col items-start gap-4 border-rose-200 bg-rose-50 p-5 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-start gap-3">
            <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-rose-600" aria-hidden="true" />
            <div>
              <h2 className="font-semibold text-rose-900">Dashboard data could not be loaded</h2>
              <p role="alert" className="mt-1 text-sm text-rose-700">{requestErrorMessage(error)}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => void refetch()}
            className="rounded-lg bg-white px-4 py-2 text-sm font-semibold text-rose-800 shadow-sm ring-1 ring-rose-200 hover:bg-rose-100"
          >
            Try again
          </button>
        </Card>
      )}

      {data && (
        <>
          {allCountsZero && (
            <div className="rounded-xl border border-blue-100 bg-blue-50 px-4 py-3 text-sm text-blue-800">
              No operational records yet. Statistics will appear here as orders, vendors, and riders are added.
            </div>
          )}

          {!hasVisibleContent && (
            <div role="status" className="rounded-xl border border-slate-200 bg-white px-5 py-8 text-center text-sm text-slate-500">
              No dashboard metrics match “{search}”.
            </div>
          )}

          {visibleOrderCards.length > 0 && (
            <section aria-labelledby="order-statistics-title">
              <div className="mb-3 flex items-center justify-between">
                <h2 id="order-statistics-title" className="text-base font-bold text-slate-900">Order statistics</h2>
                {isFetching && <span className="text-xs text-slate-500">Updating…</span>}
              </div>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-5">
                {visibleOrderCards.map(({ key, label, icon, tone }) => (
                  <MetricCard key={key} label={label} value={data[key]} icon={icon} tone={tone} />
                ))}
              </div>
            </section>
          )}

          {(matches('delivery performance') || matches('order distribution') || matches('vendor distribution') || matches('vendor performance')
            || matches('active riders') || matches('operations health')) && (
            <section aria-labelledby="network-analytics-title">
              <div className="mb-3 flex items-center justify-between">
                <h2 id="network-analytics-title" className="text-base font-bold text-slate-900">Network analytics</h2>
                <span className="text-xs text-slate-500">Aggregate platform data</span>
              </div>
              <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
                {matches('delivery performance') && (
                  <Card className="min-w-0 p-4 sm:p-5">
                    <h3 className="font-semibold text-slate-900">Delivery performance</h3>
                    <p className="mt-1 text-sm text-slate-500">Completed deliveries by date and success rate</p>
                    <div className="mt-5 h-64">
                      {hasPerformanceData ? (
                        <ResponsiveContainer width="100%" height="100%">
                          <LineChart data={data.daily_performance} margin={{ top: 8, right: 12, bottom: 4, left: 0 }}>
                            <CartesianGrid stroke="#E2E8F0" strokeDasharray="3 3" />
                            <XAxis
                              dataKey="date"
                              tickFormatter={(value: string) => new Date(`${value}T00:00:00`).toLocaleDateString(undefined, { month: 'short', day: 'numeric' })}
                              tick={{ fill: '#64748B', fontSize: 11 }}
                              axisLine={false}
                              tickLine={false}
                            />
                            <YAxis yAxisId="orders" allowDecimals={false} tick={{ fill: '#64748B', fontSize: 11 }} axisLine={false} tickLine={false} />
                            <YAxis yAxisId="rate" orientation="right" domain={[0, 100]} unit="%" tick={{ fill: '#64748B', fontSize: 11 }} axisLine={false} tickLine={false} />
                            <Tooltip
                              labelFormatter={(value) => new Date(`${String(value)}T00:00:00`).toLocaleDateString()}
                              formatter={(value, name) => [name === 'Success rate' ? `${value}%` : formatNumber(Number(value)), name]}
                            />
                            <Legend />
                            <Line yAxisId="orders" type="monotone" dataKey="delivered_orders" name="Delivered" stroke="#10B981" strokeWidth={2} dot={false} />
                            <Line yAxisId="orders" type="monotone" dataKey="failed_orders" name="Failed" stroke="#EF4444" strokeWidth={2} dot={false} />
                            <Line yAxisId="rate" type="monotone" dataKey="success_rate" name="Success rate" stroke="#EC008C" strokeWidth={2} dot={false} />
                          </LineChart>
                        </ResponsiveContainer>
                      ) : (
                        <ChartEmptyState message="No completed deliveries in the selected date range." />
                      )}
                    </div>
                  </Card>
                )}

                {matches('order distribution') && (
                  <Card className="min-w-0 p-4 sm:p-5">
                    <h3 className="font-semibold text-slate-900">Order distribution</h3>
                    <p className="mt-1 text-sm text-slate-500">Orders by current status in the selected date range</p>
                    <div className="mt-5 h-64">
                      {hasOrderData ? (
                        <ResponsiveContainer width="100%" height="100%">
                          <BarChart data={orderChartData} layout="vertical" margin={{ top: 4, right: 12, bottom: 4, left: 8 }}>
                            <CartesianGrid stroke="#E2E8F0" horizontal={false} />
                            <XAxis type="number" allowDecimals={false} tick={{ fill: '#64748B', fontSize: 12 }} axisLine={false} tickLine={false} />
                            <YAxis type="category" dataKey="label" width={122} tick={{ fill: '#475569', fontSize: 11 }} axisLine={false} tickLine={false} />
                            <Tooltip formatter={(value) => formatNumber(Number(value))} cursor={{ fill: '#F8FAFC' }} />
                            <Bar dataKey="count" name="Orders" radius={[0, 5, 5, 0]} barSize={20}>
                              {orderStatuses.map(({ key, color }) => (
                                <Cell key={key} fill={color} />
                              ))}
                            </Bar>
                          </BarChart>
                        </ResponsiveContainer>
                      ) : (
                        <ChartEmptyState message="No orders to show for the selected metrics." />
                      )}
                    </div>
                  </Card>
                )}

                {matches('vendor distribution') && (
                  <Card className="min-w-0 p-4 sm:p-5">
                    <h3 className="font-semibold text-slate-900">Vendor distribution</h3>
                    <p className="mt-1 text-sm text-slate-500">Orders across registered vendors</p>
                    <div className="mt-5 grid min-h-64 grid-cols-1 items-center gap-3 sm:grid-cols-[1fr_1fr]">
                      {hasVendorData ? (
                        <>
                          <div className="h-56 min-w-0">
                            <ResponsiveContainer width="100%" height="100%">
                              <PieChart>
                                <Pie
                                  data={vendorChartData}
                                  dataKey="total_orders"
                                  nameKey="vendor_name"
                                  innerRadius={58}
                                  outerRadius={88}
                                  paddingAngle={3}
                                  stroke="none"
                                >
                                {vendorChartData.map(({ vendor_id, color }) => (
                                  <Cell key={vendor_id} fill={color} />
                                  ))}
                                </Pie>
                                <Tooltip formatter={(value) => formatNumber(Number(value))} />
                              </PieChart>
                            </ResponsiveContainer>
                          </div>
                          <ul className="space-y-3">
                            {vendorChartData.map(({ vendor_id, vendor_name, total_orders, color }) => (
                              <li key={vendor_id} className="flex items-center justify-between gap-3 text-sm">
                                <span className="flex items-center gap-2 text-slate-600">
                                  <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: color }} />
                                  {vendor_name}
                                </span>
                                <span className="font-semibold tabular-nums text-slate-900">{formatNumber(total_orders)}</span>
                              </li>
                            ))}
                          </ul>
                        </>
                      ) : (
                        <div className="sm:col-span-2">
                          <ChartEmptyState message="No registered vendors have orders in the selected range." />
                        </div>
                      )}
                    </div>
                  </Card>
                )}

                {matches('vendor performance') && (
                  <Card className="min-w-0 overflow-hidden p-4 sm:p-5">
                    <div>
                      <h3 className="font-semibold text-slate-900">Vendor performance</h3>
                      <p className="mt-1 text-sm text-slate-500">Vendor-level delivery results</p>
                    </div>
                    <div className="mt-4 overflow-x-auto">
                      <table className="w-full min-w-[470px] text-left text-sm">
                        <thead>
                          <tr className="border-y border-slate-100 text-xs font-semibold uppercase tracking-wide text-slate-500">
                            <th className="py-3 pr-4">Vendor</th>
                            <th className="px-3 py-3">Orders</th>
                            <th className="px-3 py-3">Delivered</th>
                            <th className="px-3 py-3">Failed</th>
                            <th className="py-3 pl-3">Success rate</th>
                          </tr>
                        </thead>
                        <tbody>
                          {vendorChartData.length ? vendorChartData.map((vendor) => (
                            <tr key={vendor.vendor_id} className="border-b border-slate-50 last:border-0">
                              <td className="py-3 pr-4 font-medium text-slate-800">{vendor.vendor_name}</td>
                              <td className="px-3 py-3 tabular-nums text-slate-600">{formatNumber(vendor.total_orders)}</td>
                              <td className="px-3 py-3 tabular-nums text-slate-600">{formatNumber(vendor.delivered_orders)}</td>
                              <td className="px-3 py-3 tabular-nums text-slate-600">{formatNumber(vendor.failed_orders)}</td>
                              <td className="py-3 pl-3 font-semibold tabular-nums text-slate-800">
                                {vendor.success_rate === null ? '—' : `${vendor.success_rate}%`}
                              </td>
                            </tr>
                          )) : (
                            <tr>
                              <td colSpan={5} className="py-8 text-center text-sm text-slate-500">No registered vendors.</td>
                            </tr>
                          )}
                        </tbody>
                      </table>
                    </div>
                  </Card>
                )}

                {matches('active riders') && (
                  <Card className="min-w-0 overflow-hidden p-4 sm:p-5">
                    <div className="flex items-start justify-between gap-3">
                      <div>
                        <h3 className="font-semibold text-slate-900">Rider performance</h3>
                        <p className="mt-1 text-sm text-slate-500">Cross-vendor assignments and delivery history</p>
                      </div>
                      <span className="grid h-10 w-10 place-items-center rounded-xl bg-blue-50 text-blue-700">
                        <UsersRound className="h-5 w-5" aria-hidden="true" />
                      </span>
                    </div>
                    <div className="mt-4 overflow-x-auto">
                      <table className="w-full min-w-[700px] text-left text-sm">
                        <thead>
                          <tr className="border-y border-slate-100 text-xs font-semibold uppercase tracking-wide text-slate-500">
                            <th className="py-3 pr-4">Rider</th>
                            <th className="px-3 py-3">Assigned</th>
                            <th className="px-3 py-3">Completed</th>
                            <th className="px-3 py-3">Current progress</th>
                            <th className="py-3 pl-3">Vendor activity</th>
                          </tr>
                        </thead>
                        <tbody>
                          {data.rider_performance.length ? data.rider_performance.map((rider) => (
                            <tr key={rider.rider_id} className="border-b border-slate-50 align-top last:border-0">
                              <td className="py-3 pr-4">
                                <span className="font-medium text-slate-800">{rider.rider_name || 'Unnamed rider'}</span>
                                {!rider.is_active && <span className="ml-2 rounded-full bg-slate-100 px-2 py-0.5 text-xs text-slate-500">Deactivated</span>}
                              </td>
                              <td className="px-3 py-3 tabular-nums text-slate-600">{formatNumber(rider.assigned_orders)}</td>
                              <td className="px-3 py-3 tabular-nums text-slate-600">{formatNumber(rider.completed_deliveries)}</td>
                              <td className="px-3 py-3 text-slate-600">
                                {rider.current_delivery_progress
                                  ? `${rider.current_delivery_progress.status_label} · ${rider.current_delivery_progress.order_number}`
                                  : 'No active delivery'}
                              </td>
                              <td className="py-3 pl-3 text-slate-600">
                                {rider.vendor_activity.length
                                  ? rider.vendor_activity.map((activity) => `${activity.vendor_name} (${activity.assigned_orders})`).join(', ')
                                  : '—'}
                              </td>
                            </tr>
                          )) : (
                            <tr>
                              <td colSpan={5} className="py-8 text-center text-sm text-slate-500">No rider accounts to show.</td>
                            </tr>
                          )}
                        </tbody>
                      </table>
                    </div>
                  </Card>
                )}

                {matches('operations health') && (
                  <Card className="flex items-center justify-between gap-4 p-4 sm:p-5">
                    <div className="min-w-0 flex-1">
                      <div className="flex items-start gap-3">
                        <span className={`grid h-10 w-10 shrink-0 place-items-center rounded-xl ${data.operations_health.status === 'attention' ? 'bg-amber-50 text-amber-700' : 'bg-emerald-50 text-emerald-700'}`}>
                          <Activity className="h-5 w-5" aria-hidden="true" />
                        </span>
                        <div>
                          <h3 className="font-semibold text-slate-900">Operations health</h3>
                          <p className="mt-1 text-sm text-slate-500">Live dispatch and delivery indicators</p>
                          <p className={`mt-3 flex items-center gap-2 text-sm font-semibold ${data.operations_health.status === 'attention' ? 'text-amber-700' : 'text-emerald-700'}`}>
                            <Radio className="h-4 w-4" aria-hidden="true" />
                            {data.operations_health.status === 'attention' ? 'Attention required' : 'Operational'}
                          </p>
                        </div>
                      </div>
                      <dl className="mt-5 grid grid-cols-2 gap-3">
                        <div className="rounded-lg bg-slate-50 p-3">
                          <dt className="text-xs text-slate-500">Unassigned ready for pickup</dt>
                          <dd className="mt-1 text-xl font-bold tabular-nums text-slate-900">{formatNumber(data.operations_health.unassigned_ready_orders)}</dd>
                        </div>
                        <div className="rounded-lg bg-slate-50 p-3">
                          <dt className="text-xs text-slate-500">In-progress deliveries</dt>
                          <dd className="mt-1 text-xl font-bold tabular-nums text-slate-900">{formatNumber(data.operations_health.in_progress_deliveries)}</dd>
                        </div>
                      </dl>
                    </div>
                    <span className={`h-2.5 w-2.5 shrink-0 rounded-full ring-4 ${data.operations_health.status === 'attention' ? 'bg-amber-500 ring-amber-50' : 'bg-emerald-500 ring-emerald-50'}`} aria-label={data.operations_health.status} />
                  </Card>
                )}
              </div>
            </section>
          )}

          {visibleManagementCards.length > 0 && (
            <section aria-labelledby="management-statistics-title">
              <h2 id="management-statistics-title" className="mb-3 text-base font-bold text-slate-900">Management statistics</h2>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
                {visibleManagementCards.map(({ key, label, icon, tone }) => (
                  <MetricCard key={key} label={label} value={data[key]} icon={icon} tone={tone} />
                ))}
              </div>
            </section>
          )}
        </>
      )}
    </div>
  )
}

export default SuperAdminDashboard
