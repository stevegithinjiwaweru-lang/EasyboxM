import { useQuery } from '@tanstack/react-query'
import { isAxiosError } from 'axios'
import { MapPin, Truck, UserRound } from 'lucide-react'
import { Card } from '../components/ui/Card'
import { EmptyPanel, ErrorPanel, LoadingPanel } from '../components/ui/StatePanel'
import { apiClient } from '../lib/apiClient'
import type { ApiErrorResponse } from '../types/api'
import { useBranchSelection } from '../auth/BranchContext'
import { useAuth } from '../auth/useAuth'
import { userQueryScope } from '../auth/queryScope'

type Summary = { active_riders: { id: string; name: string; status: string; is_available: boolean; assigned_orders: number }[] }

function message(error: unknown) {
  if (isAxiosError<ApiErrorResponse>(error) && typeof error.response?.data?.detail === 'string') return error.response.data.detail
  return error instanceof Error ? error.message : 'Unable to load rider activity.'
}

export default function VendorRiderActivity() {
  const { user } = useAuth()
  const { selectedBranchId } = useBranchSelection()
  const query = useQuery({
    queryKey: ['vendor-summary', ...userQueryScope(user), selectedBranchId],
    meta: { branchId: selectedBranchId || undefined },
    queryFn: async () => (await apiClient.get<Summary>('/orders/vendor-summary/', { params: selectedBranchId ? { branch_id: selectedBranchId } : {} })).data,
  })
  return <div className="mx-auto max-w-[1100px] space-y-6"><div><p className="text-sm font-semibold text-violet-700">Live delivery operations</p><h1 className="mt-1 text-2xl font-bold text-[#21133D]">Rider Activity</h1><p className="mt-1 text-sm text-slate-500">Riders currently assigned to this vendor’s active orders.</p></div>{query.isLoading ? <LoadingPanel /> : query.isError ? <ErrorPanel message={message(query.error)} onRetry={() => query.refetch()} /> : query.data?.active_riders.length ? <div className="grid gap-4 md:grid-cols-2">{query.data.active_riders.map((rider) => <Card key={rider.id} className="p-5"><div className="flex items-start gap-4"><span className="grid h-12 w-12 place-items-center rounded-xl bg-violet-50 text-violet-700"><Truck className="h-6 w-6" /></span><div className="min-w-0 flex-1"><div className="flex items-center justify-between gap-2"><h2 className="truncate font-bold text-slate-900">{rider.name}</h2><span className={`rounded-full px-2.5 py-1 text-[10px] font-bold ${rider.is_available ? 'bg-emerald-50 text-emerald-700' : 'bg-slate-100 text-slate-600'}`}>{rider.is_available ? 'AVAILABLE' : 'UNAVAILABLE'}</span></div><div className="mt-3 flex flex-wrap gap-4 text-xs text-slate-600"><span className="flex items-center gap-1"><UserRound className="h-3.5 w-3.5" />Easybox managed</span><span className="flex items-center gap-1"><Truck className="h-3.5 w-3.5" />{rider.assigned_orders} assigned orders</span></div><p className="mt-3 flex items-center gap-1 text-xs text-slate-400"><MapPin className="h-3.5 w-3.5" />Current location is not shared.</p></div></div></Card>)}</div> : <EmptyPanel title="No active rider assignments" message="Rider activity will appear while riders are handling your vendor’s deliveries." />}</div>
}
