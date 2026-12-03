import { Text, View } from 'react-native'
import type { OrderStatus } from '../lib/types'

const styles: Record<string, { backgroundColor: string; color: string; label: string }> = {
  ASSIGNED: { backgroundColor: '#F0E9F8', color: '#5D2E8C', label: 'Assigned' },
  ACCEPTED: { backgroundColor: '#F0E9F8', color: '#5D2E8C', label: 'Accepted' },
  PICKED_UP: { backgroundColor: '#FFF3E4', color: '#B9640A', label: 'Picked up' },
  IN_TRANSIT: { backgroundColor: '#E9F2FF', color: '#245DA8', label: 'In transit' },
  DELIVERED: { backgroundColor: '#E8F6EF', color: '#178A56', label: 'Delivered' },
  FAILED: { backgroundColor: '#FDECEF', color: '#C73545', label: 'Failed' },
  CANCELLED: { backgroundColor: '#F0F0F1', color: '#647083', label: 'Cancelled' },
}

export function StatusPill({ status }: { status: OrderStatus }) {
  const style = styles[status] ?? { backgroundColor: '#F0F0F1', color: '#647083', label: status.replaceAll('_', ' ') }
  return (
    <View style={{ backgroundColor: style.backgroundColor, borderRadius: 999, paddingHorizontal: 10, paddingVertical: 5 }}>
      <Text style={{ color: style.color, fontSize: 12, fontWeight: '700' }}>{style.label}</Text>
    </View>
  )
}
