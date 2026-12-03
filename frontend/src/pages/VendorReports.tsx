import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { isAxiosError } from 'axios'
import { BarChart3, CheckCircle2, Package, XCircle } from 'lucide-react'
import { Card } from '../components/ui/Card'
import { EmptyPanel, ErrorPanel, LoadingPanel } from '../components/ui/StatePanel'
import { apiClient } from '../lib/apiClient'
import type { ApiErrorResponse } from '../types/api'
import { useBranchSelection } from '../auth/BranchContext'
import { useAuth } from '../auth/useAuth'
import { userQueryScope } from '../auth/queryScope'

type Summary = {
  total_orders: number
  delivered: number
  failed: number
  pending_dispatch: number
  success_rate: number | null
  source_breakdown: { source: string; count: number }[]
  daily_performance: { date: string; total_orders: number; delivered_orders: number; failed_orders: number }[]
  active_riders: { id: string; name: string; assigned_orders: number }[]
}

function message(error: unknown) {
  if (isAxiosError<ApiErrorResponse>(error) && typeof error.response?.data?.detail === 'string') return error.response.data.detail
  return error instanceof Error ? error.message : 'Unable to load vendor analytics.'
}

export default function VendorReports() {
  const { user } = useAuth()
  const { selectedBranchId } = useBranchSelection()
  const [start, setStart] = useState('')
  const [end, setEnd] = useState('')
  const query = useQuery({
    queryKey: ['vendor-summary', ...userQueryScope(user), selectedBranchId, start, end],
    meta: { branchId: selectedBranchId || undefined },
    queryFn: async () => (await apiClient.get<Summary>('/orders/vendor-summary/', { params: { ...(start ? { start_date: start } : {}), ...(end ? { end_date: end } : {}), ...(selectedBranchId ? { branch_id: selectedBranchId } : {}) } })).data,
  })
  const data = query.data
  return <div className="mx-auto max-w-[1300px] space-y-6"><div><p className="text-sm font-semibold text-violet-700">Vendor analytics</p><h1 className="mt-1 text-2xl font-bold text-[#21133D]">Reports & Analytics</h1><p className="mt-1 text-sm text-slate-500">Vendor-restricted figures calculated from order records.</p></div><Card className="grid gap-3 p-4 sm:grid-cols-2"><label className="text-xs font-semibold text-slate-500">From<input type="date" value={start} onChange={(event) => setStart(event.target.value)} className="mt-1 block h-10 w-full rounded-lg border border-violet-100 px-3 text-sm" /></label><label className="text-xs font-semibold text-slate-500">To<input type="date" value={end} onChange={(event) => setEnd(event.target.value)} className="mt-1 block h-10 w-full rounded-lg border border-violet-100 px-3 text-sm" /></label></Card>
    {query.isLoading ? <LoadingPanel /> : query.isError ? <ErrorPanel message={message(query.error)} onRetry={() => query.refetch()} /> : data ? <><div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">{[
      { Icon: Package, label: 'Total orders', value: data.total_orders },
      { Icon: CheckCircle2, label: 'Delivered', value: data.delivered },
      { Icon: XCircle, label: 'Failed', value: data.failed },
      { Icon: BarChart3, label: 'Delivery success', value: data.success_rate === null ? '—' : `${data.success_rate}%` },
    ].map(({ Icon, label, value }) => <Card key={label} className="p-5"><div className="flex items-center gap-3"><span className="grid h-10 w-10 place-items-center rounded-xl bg-violet-50 text-violet-700"><Icon className="h-5 w-5" /></span><div><p className="text-xs text-slate-500">{label}</p><p className="text-2xl font-bold text-[#21133D]">{value}</p></div></div></Card>)}</div><div className="grid gap-5 lg:grid-cols-2"><Card className="p-5"><h2 className="font-bold text-[#21133D]">Order source breakdown</h2>{data.source_breakdown.length ? <div className="mt-4 space-y-3">{data.source_breakdown.map((source) => <div key={source.source} className="flex items-center gap-3"><span className="flex-1 text-sm">{source.source}</span><div className="h-2 w-2/5 rounded-full bg-violet-100"><div className="h-full rounded-full bg-violet-600" style={{ width: `${data.total_orders ? Math.max(4, source.count / data.total_orders * 100) : 0}%` }} /></div><strong className="w-10 text-right text-sm">{source.count}</strong></div>)}</div> : <div className="mt-4"><EmptyPanel title="No source data" message="No orders are present in this range." /></div>}</Card><Card className="p-5"><h2 className="font-bold text-[#21133D]">Rider performance</h2>{data.active_riders.length ? <div className="mt-4 divide-y divide-slate-100">{data.active_riders.map((rider) => <div key={rider.id} className="flex justify-between py-3 text-sm"><span>{rider.name}</span><strong>{rider.assigned_orders} active orders</strong></div>)}</div> : <div className="mt-4"><EmptyPanel title="No active rider assignments" message="There are no live assignments in this period." /></div>}</Card></div><Card className="p-5"><h2 className="font-bold text-[#21133D]">Daily order history</h2>{data.daily_performance.length ? <div className="mt-4 overflow-x-auto"><table className="w-full min-w-[560px] text-left text-sm"><thead className="bg-[#F8F6FB] text-xs uppercase text-slate-500"><tr><th className="px-3 py-2">Date</th><th className="px-3 py-2">Total orders</th><th className="px-3 py-2">Delivered</th><th className="px-3 py-2">Failed</th></tr></thead><tbody className="divide-y divide-slate-100">{data.daily_performance.map((day) => <tr key={day.date}><td className="px-3 py-3">{day.date}</td><td className="px-3 py-3">{day.total_orders}</td><td className="px-3 py-3 text-emerald-700">{day.delivered_orders}</td><td className="px-3 py-3 text-rose-700">{day.failed_orders}</td></tr>)}</tbody></table></div> : <div className="mt-4"><EmptyPanel title="No daily history" message="There are no orders in this reporting period." /></div>}<p className="mt-4 border-t border-slate-100 pt-4 text-xs text-slate-500">Vendor CSV/Excel export is not provided by the backend. Reports are read-only and do not generate simulated downloads.</p></Card></> : <EmptyPanel />}</div>
}
