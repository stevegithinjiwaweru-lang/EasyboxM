import { isActiveOrder, orderProgress } from './orders'
import type { Order } from './types'

const baseOrder = {
  id: 'order-1',
  order_number: 'EBX-001',
  vendor: 'vendor-1',
  vendor_name: 'Zucchini',
  branch: 'branch-1',
  branch_name: 'Main',
  source: 'MANUAL',
  customer_name: 'Test Customer',
  customer_phone: '0712345678',
  delivery_address: 'Example Road',
  delivery_area: 'Nairobi',
  store_collection_point: null,
  delivery_instructions: '',
  delivery_notes: null,
  status: 'ASSIGNED',
  delivery_outcome: null,
  completed_at: null,
  created_at: '2026-12-03T10:00:00Z',
  updated_at: '2026-12-03T10:00:00Z',
} satisfies Order

describe('rider order helpers', () => {
  it('only treats assigned workflow statuses as active', () => {
    expect(isActiveOrder(baseOrder)).toBe(true)
    expect(isActiveOrder({ ...baseOrder, status: 'DELIVERED' })).toBe(false)
  })

  it('maps the rider workflow to explicit progress steps', () => {
    expect(orderProgress('ASSIGNED')).toBe(0)
    expect(orderProgress('ACCEPTED')).toBe(1)
    expect(orderProgress('PICKED_UP')).toBe(2)
    expect(orderProgress('IN_TRANSIT')).toBe(3)
    expect(orderProgress('DELIVERED')).toBe(4)
  })
})
