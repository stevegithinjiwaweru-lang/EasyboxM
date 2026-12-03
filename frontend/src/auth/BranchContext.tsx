import { createContext, useContext } from 'react'

export type AssignedBranch = {
  id: string
  vendor?: string
  name: string
  code: string
  physical_location: string
  contact_person?: string
  contact_phone?: string
  contact_email?: string
  status: 'ACTIVE' | 'INACTIVE'
  active_dispatcher_count: number
}

export type BranchContextValue = {
  branches: AssignedBranch[]
  selectedBranchId: string
  setSelectedBranchId: (id: string) => void
  isLoading: boolean
  refreshBranches: () => Promise<void>
}

export const BranchContext = createContext<BranchContextValue>({
  branches: [],
  selectedBranchId: '',
  setSelectedBranchId: () => undefined,
  isLoading: false,
  refreshBranches: async () => undefined,
})

export function useBranchSelection() {
  return useContext(BranchContext)
}
