import { api } from './api'
import type { DeliveryRecord, Order, OrderStatus } from './types'

const activeStatuses: OrderStatus[] = ['ASSIGNED', 'ACCEPTED', 'PICKED_UP', 'IN_TRANSIT']

export function isActiveOrder(order: Order) {
  return activeStatuses.includes(order.status)
}

export function orderProgress(status: OrderStatus) {
  const steps: OrderStatus[] = ['ASSIGNED', 'ACCEPTED', 'PICKED_UP', 'IN_TRANSIT', 'DELIVERED']
  return Math.max(0, steps.indexOf(status))
}

export async function fetchOrders() {
  const { data } = await api.get<Order[] | { results: Order[] }>('/orders/')
  return Array.isArray(data) ? data : data.results
}

export async function fetchOrder(id: string) {
  const { data } = await api.get<Order>(`/orders/${id}/`)
  return data
}

export async function updateDelivery(
  orderId: string,
  status: 'ACCEPTED' | 'PICKED_UP' | 'IN_TRANSIT',
) {
  const { data } = await api.post<Order>(`/orders/${orderId}/delivery-update/`, { status })
  return data
}

export type DeliverySubmission = {
  status: 'DELIVERED' | 'FAILED'
  photoUri?: string
  customerName?: string
  comments?: string
  failureReason?: string
  latitude?: number
  longitude?: number
}

export async function submitDelivery(orderId: string, submission: DeliverySubmission) {
  const form = new FormData()
  form.append('status', submission.status)
  if (submission.photoUri) {
    const extension = submission.photoUri.split('.').pop()?.toLowerCase() || 'jpg'
    form.append('photo', {
      uri: submission.photoUri,
      name: `delivery-${orderId}.${extension}`,
      type: extension === 'png' ? 'image/png' : 'image/jpeg',
    } as unknown as Blob)
  }
  if (submission.customerName) form.append('customer_name', submission.customerName)
  if (submission.comments) form.append('comments', submission.comments)
  if (submission.failureReason) form.append('failure_reason', submission.failureReason)
  if (submission.latitude !== undefined) form.append('latitude', String(submission.latitude))
  if (submission.longitude !== undefined) form.append('longitude', String(submission.longitude))
  const { data } = await api.post<Order>(`/orders/${orderId}/delivery-update/`, form, {
  })
  return data
}

export async function fetchDeliveryRecord(orderId: string) {
  const { data } = await api.get<DeliveryRecord>(`/orders/${orderId}/delivery-record/`)
  return data
}

export async function fetchHistory() {
  const { data } = await api.get<Order[] | { results: Order[] }>('/orders/rider-history/?days=30')
  return Array.isArray(data) ? data : data.results
}

export async function setAvailability(isAvailable: boolean) {
  const { data } = await api.patch<{ is_available: boolean }>(
    '/auth/rider/availability/',
    { is_available: isAvailable },
  )
  return data.is_available
}
