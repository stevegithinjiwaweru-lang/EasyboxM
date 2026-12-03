import { QueryCache, QueryClient } from '@tanstack/react-query'

export const BRANCH_ACCESS_REVOKED_EVENT = 'easybox:branch-access-revoked'

export function notifyBranchAccessRevoked(branchId: string) {
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new CustomEvent(BRANCH_ACCESS_REVOKED_EVENT, { detail: { branchId } }))
  }
}

function responseStatus(error: unknown) {
  if (typeof error !== 'object' || error === null || !('response' in error)) return undefined
  const response = (error as { response?: { status?: unknown } }).response
  return typeof response?.status === 'number' ? response.status : undefined
}

export function createAppQueryClient() {
  const queryCache = new QueryCache({
    onError: (error, query) => {
      const branchId = query.meta?.branchId
      const status = responseStatus(error)
      if (typeof branchId === 'string' && (status === 403 || status === 404)) {
        notifyBranchAccessRevoked(branchId)
      }
    },
  })

  return new QueryClient({
    queryCache,
    defaultOptions: {
      queries: { staleTime: 30_000, retry: 1, refetchOnWindowFocus: true },
    },
  })
}
