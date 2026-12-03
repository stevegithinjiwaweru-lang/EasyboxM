import { useEffect, useState } from 'react'
import { apiClient } from './apiClient'

export type VendorBranding = {
  id: string
  business_name: string
  hostname: string
  logo: string | null
  status: 'PENDING' | 'ACTIVE' | 'SUSPENDED' | 'INACTIVE' | 'ARCHIVED'
  vendor_portal_enabled: boolean
}

const platformHosts = new Set([
  'localhost',
  '127.0.0.1',
  'easybox.ke',
  'www.easybox.ke',
  'api.easybox.ke',
])

export function isVendorHostname(hostname = window.location.hostname) {
  const host = hostname.toLowerCase()
  return !platformHosts.has(host)
    && (host.endsWith('.localhost') || host.endsWith('.easybox.ke'))
}

export function useVendorBranding() {
  const hostname = window.location.hostname.toLowerCase()
  const [data, setData] = useState<VendorBranding>()
  const [isLoading, setIsLoading] = useState(isVendorHostname(hostname))
  const [isError, setIsError] = useState(false)

  useEffect(() => {
    if (!isVendorHostname(hostname)) {
      setIsLoading(false)
      return
    }

    let active = true
    apiClient.get<VendorBranding>('/vendors/resolve-host/')
      .then((response) => {
        if (active) setData(response.data)
      })
      .catch(() => {
        if (active) setIsError(true)
      })
      .finally(() => {
        if (active) setIsLoading(false)
      })

    return () => { active = false }
  }, [hostname])

  return { data, isLoading, isError }
}
