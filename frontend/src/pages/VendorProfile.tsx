import { useQuery } from '@tanstack/react-query'
import { isAxiosError } from 'axios'
import { Building2, MapPin, Phone, Mail, UserRound } from 'lucide-react'
import { Card } from '../components/ui/Card'
import { EmptyPanel, ErrorPanel, LoadingPanel } from '../components/ui/StatePanel'
import { apiClient } from '../lib/apiClient'
import type { ApiErrorResponse } from '../types/api'
import { useAuth } from '../auth/useAuth'
import { userQueryScope } from '../auth/queryScope'

type Vendor = { id: string; business_name: string; logo: string | null; contact_person: string; phone_number: string; email: string; physical_address: string; operating_areas: string; status: string }

function message(error: unknown) {
  if (isAxiosError<ApiErrorResponse>(error) && typeof error.response?.data?.detail === 'string') return error.response.data.detail
  return error instanceof Error ? error.message : 'Unable to load vendor profile.'
}

export default function VendorProfile() {
  const { user } = useAuth()
  const scope = userQueryScope(user)
  const query = useQuery({
    queryKey: ['own-vendor-profile', ...scope],
    queryFn: async () => {
      const response = await apiClient.get<Vendor[]>('/vendors/')
      return response.data[0] ?? null
    },
  })
  if (query.isLoading) return <LoadingPanel message="Loading vendor profile…" />
  if (query.isError) return <ErrorPanel message={message(query.error)} onRetry={() => query.refetch()} />
  if (!query.data) return <EmptyPanel title="Vendor profile unavailable" message="This account is not associated with a vendor." />
  const vendor = query.data
  const rows = [
    { label: 'Business name', value: vendor.business_name, icon: Building2 },
    { label: 'Contact person', value: vendor.contact_person, icon: UserRound },
    { label: 'Phone number', value: vendor.phone_number, icon: Phone },
    { label: 'Email', value: vendor.email || 'Not provided', icon: Mail },
    { label: 'Physical address', value: vendor.physical_address || 'Not provided', icon: MapPin },
    { label: 'Operating areas', value: vendor.operating_areas || 'Not provided', icon: MapPin },
  ]
  return <div className="mx-auto max-w-5xl space-y-6"><div><p className="text-sm font-semibold text-violet-700">Business account</p><h1 className="mt-1 text-2xl font-bold text-[#21133D]">Vendor Profile</h1><p className="mt-1 text-sm text-slate-500">Vendor account information registered with Easybox.</p></div><Card className="overflow-hidden"><div className="flex flex-col gap-5 bg-gradient-to-r from-[#342054] to-[#7351A0] p-6 text-white sm:flex-row sm:items-center">{vendor.logo ? <img src={vendor.logo} alt={`${vendor.business_name} logo`} className="h-20 w-20 rounded-xl bg-white object-contain p-2" /> : <span className="grid h-20 w-20 place-items-center rounded-xl bg-white/10"><Building2 className="h-8 w-8" /></span>}<div><h2 className="text-xl font-bold">{vendor.business_name}</h2><span className="mt-2 inline-flex rounded-full bg-white/15 px-3 py-1 text-xs font-semibold">{vendor.status}</span></div></div><div className="grid gap-5 p-6 sm:grid-cols-2">{rows.map(({ label, value, icon: Icon }) => <div key={label} className="flex gap-3"><span className="grid h-9 w-9 shrink-0 place-items-center rounded-lg bg-violet-50 text-violet-700"><Icon className="h-4 w-4" /></span><div><p className="text-xs font-semibold uppercase text-slate-400">{label}</p><p className="mt-1 text-sm font-medium text-slate-800">{value}</p></div></div>)}</div><div className="border-t border-slate-100 bg-slate-50 px-6 py-4 text-xs text-slate-500">Profile changes, including branding and hostname configuration, are managed by Easybox administrators.</div></Card></div>
}
