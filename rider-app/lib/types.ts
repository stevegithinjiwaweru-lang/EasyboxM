export type Rider = {
  id: string
  phone_number: string
  email: string | null
  first_name: string
  last_name: string
  role: 'RIDER'
  is_active: boolean
  is_available: boolean
  assigned_vendors?: string[]
  assigned_branches?: string[]
}

export type OrderStatus =
  | 'ASSIGNED'
  | 'ACCEPTED'
  | 'PICKED_UP'
  | 'IN_TRANSIT'
  | 'DELIVERED'
  | 'FAILED'
  | 'CANCELLED'
  | 'PENDING'
  | 'CONFIRMED'
  | 'PROCESSING'
  | 'READY_FOR_PICKUP'

export type Order = {
  id: string
  order_number: string
  vendor: string
  vendor_name: string
  branch: string | null
  branch_name: string | null
  source: string
  customer_name: string
  customer_phone: string
  delivery_address?: string
  delivery_area?: string
  store_collection_point: string | null
  delivery_instructions: string
  delivery_notes: string | null
  status: OrderStatus
  delivery_outcome: 'SUCCESSFUL' | 'UNSUCCESSFUL' | null
  completed_at: string | null
  created_at: string
  updated_at: string
}

export type DeliveryRecord = {
  id: string
  order: string
  outcome: 'DELIVERED' | 'FAILED'
  failure_reason: string | null
  customer_name: string
  comments: string
  photo_url: string | null
  latitude: string | null
  longitude: string | null
  confirmed_at: string
}

export type LoginResponse = {
  token: string
  user: Omit<Rider, 'is_active' | 'is_available'> & {
    is_active?: boolean
    is_available?: boolean
  }
}
