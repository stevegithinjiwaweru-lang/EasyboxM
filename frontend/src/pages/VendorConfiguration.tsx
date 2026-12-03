import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { isAxiosError } from 'axios'
import { Building2, Clock3, MapPin, Save } from 'lucide-react'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { ErrorPanel, LoadingPanel } from '../components/ui/StatePanel'
import { apiClient } from '../lib/apiClient'
import { useAuth } from '../auth/useAuth'
import { userQueryScope } from '../auth/queryScope'

type Configuration = {
  vendor: { business_name: string; hostname: string | null; status: string }
  operational_settings: {
    accepting_orders: boolean
    temporary_suspension_until: string | null
    permitted_order_sources: string[]
    fulfilment_notes: string
  }
  notification_preferences: Record<string, boolean>
  branches: Array<{ id: string; name: string; code: string; physical_location: string; status: string }>
  service_areas: Array<{ id: string; name: string; description: string; is_active: boolean }>
}

function errorMessage(error: unknown) {
  if (isAxiosError<{ detail?: string }>(error) && error.response?.data?.detail) return error.response.data.detail
  return error instanceof Error ? error.message : 'Unable to save vendor configuration.'
}

export default function VendorConfiguration() {
  const { user } = useAuth()
  const scope = userQueryScope(user)
  const queryClient = useQueryClient()
  const [notice, setNotice] = useState('')
  const query = useQuery({
    queryKey: ['vendor-configuration', ...scope],
    queryFn: async () => (await apiClient.get<Configuration>('/vendors/configuration/')).data,
  })
  const mutation = useMutation({
    mutationFn: async (data: Partial<Configuration>) => apiClient.patch('/vendors/configuration/', data),
    onSuccess: () => {
      setNotice('Configuration saved successfully.')
      queryClient.invalidateQueries({ queryKey: ['vendor-configuration'] })
    },
  })

  if (query.isLoading) return <LoadingPanel message="Loading vendor configuration…" />
  if (query.isError || !query.data) return <ErrorPanel message={errorMessage(query.error)} onRetry={() => query.refetch()} />
  const configuration = query.data
  const settings = configuration.operational_settings

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div>
        <p className="text-sm font-semibold text-violet-700">Business operations</p>
        <h1 className="mt-1 text-2xl font-bold text-[#21133D]">Vendor Configuration</h1>
        <p className="mt-1 text-sm text-slate-500">Manage operational settings for {configuration.vendor.business_name}.</p>
      </div>
      {notice && <div role="status" className="rounded-lg bg-emerald-50 px-4 py-3 text-sm font-medium text-emerald-700">{notice}</div>}
      {mutation.isError && <div role="alert" className="rounded-lg bg-rose-50 px-4 py-3 text-sm text-rose-700">{errorMessage(mutation.error)}</div>}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="p-6">
          <div className="flex items-center gap-3"><Clock3 className="h-5 w-5 text-violet-700" /><h2 className="font-semibold text-slate-900">Order acceptance</h2></div>
          <label className="mt-6 flex items-center justify-between gap-4 text-sm font-medium text-slate-700">
            Accept new orders
            <input
              type="checkbox"
              checked={settings.accepting_orders}
              onChange={(event) => {
                mutation.mutate({ operational_settings: { accepting_orders: event.target.checked } } as Partial<Configuration>)
              }}
              className="h-5 w-5 accent-violet-700"
            />
          </label>
          <p className="mt-3 text-xs text-slate-500">This setting affects future order acceptance only and does not change historical orders.</p>
        </Card>
        <Card className="p-6">
          <div className="flex items-center gap-3"><Building2 className="h-5 w-5 text-violet-700" /><h2 className="font-semibold text-slate-900">Account identity</h2></div>
          <dl className="mt-5 space-y-3 text-sm">
            <div className="flex justify-between gap-4"><dt className="text-slate-500">Hostname</dt><dd className="font-medium text-slate-800">{configuration.vendor.hostname || 'Not assigned'}</dd></div>
            <div className="flex justify-between gap-4"><dt className="text-slate-500">Status</dt><dd className="font-medium text-slate-800">{configuration.vendor.status}</dd></div>
          </dl>
          <p className="mt-5 text-xs text-slate-500">Hostname and account status are managed by Easybox administrators.</p>
        </Card>
      </div>
      <Card className="p-6">
        <div className="flex items-center gap-3"><MapPin className="h-5 w-5 text-violet-700" /><h2 className="font-semibold text-slate-900">Branches and delivery areas</h2></div>
        <div className="mt-5 grid gap-4 sm:grid-cols-2">
          <div><p className="text-xs font-semibold uppercase text-slate-400">Branches</p><p className="mt-1 text-2xl font-bold text-slate-900">{configuration.branches.length}</p></div>
          <div><p className="text-xs font-semibold uppercase text-slate-400">Active service areas</p><p className="mt-1 text-2xl font-bold text-slate-900">{configuration.service_areas.filter((area) => area.is_active).length}</p></div>
        </div>
        <Button className="mt-6" onClick={() => mutation.mutate({ notification_preferences: { operational_alerts: true } } as Partial<Configuration>)} disabled={mutation.isPending}>
          <Save className="h-4 w-4" /> {mutation.isPending ? 'Saving…' : 'Save operational preferences'}
        </Button>
      </Card>
    </div>
  )
}
