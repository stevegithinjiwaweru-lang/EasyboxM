import { Pressable, Text, View } from 'react-native'
import { useRouter } from 'expo-router'
import type { Order } from '../lib/types'
import { colors } from './theme'
import { StatusPill } from './StatusPill'
import { Panel } from './Primitives'

export function OrderCard({ order }: { order: Order }) {
  const router = useRouter()
  return (
    <Pressable accessibilityRole="button" onPress={() => router.push(`/order/${order.id}`)}>
      <Panel style={{ gap: 12 }}>
        <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'flex-start', gap: 8 }}>
          <View style={{ flex: 1, gap: 4 }}>
            <Text style={{ color: colors.purple, fontWeight: '800', letterSpacing: 0.4 }}>{order.vendor_name || 'Easybox vendor'}</Text>
            <Text style={{ color: colors.ink, fontSize: 17, fontWeight: '800' }}>{order.order_number}</Text>
          </View>
          <StatusPill status={order.status} />
        </View>
        <View style={{ gap: 5 }}>
          <Text style={{ color: colors.ink, fontSize: 15, fontWeight: '600' }}>{order.customer_name}</Text>
          <Text numberOfLines={2} style={{ color: colors.muted, lineHeight: 20 }}>{order.delivery_address}, {order.delivery_area}</Text>
        </View>
      </Panel>
    </Pressable>
  )
}
