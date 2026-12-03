import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useRouter } from 'expo-router'
import { Ionicons } from '@expo/vector-icons'
import { Pressable, RefreshControl, Text, View } from 'react-native'
import { useAuth } from '../../auth/AuthContext'
import { fetchOrders, isActiveOrder, setAvailability } from '../../lib/orders'
import { OrderCard } from '../../ui/OrderCard'
import { ErrorMessage, Heading, Loading, Page, Panel } from '../../ui/Primitives'
import { NetworkStatus } from '../../ui/NetworkStatus'
import { colors } from '../../ui/theme'

export default function DashboardScreen() {
  const { rider, refreshProfile } = useAuth()
  const queryClient = useQueryClient()
  const router = useRouter()
  const orders = useQuery({ queryKey: ['rider', 'orders'], queryFn: fetchOrders, refetchInterval: 30000 })
  const availability = useMutation({
    mutationFn: setAvailability,
    onSuccess: async () => {
      await refreshProfile()
      await queryClient.invalidateQueries({ queryKey: ['rider', 'orders'] })
    },
  })
  const allOrders = orders.data ?? []
  const active = allOrders.filter(isActiveOrder)
  const counts = {
    assigned: allOrders.filter((order) => order.status === 'ASSIGNED' || order.status === 'ACCEPTED').length,
    picked: allOrders.filter((order) => order.status === 'PICKED_UP').length,
    transit: allOrders.filter((order) => order.status === 'IN_TRANSIT').length,
    completed: allOrders.filter((order) => order.status === 'DELIVERED').length,
    failed: allOrders.filter((order) => order.status === 'FAILED').length,
  }

  return (
    <Page>
      <NetworkStatus />
      <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', gap: 12 }}>
        <View style={{ gap: 3, flex: 1 }}>
          <Text style={{ color: colors.muted, fontSize: 14 }}>Good to see you</Text>
          <Text style={{ color: colors.ink, fontSize: 25, fontWeight: '900' }}>{rider?.first_name || 'Rider'}</Text>
        </View>
        <Pressable accessibilityLabel="Open profile" onPress={() => router.push('/(tabs)/profile')} style={{ width: 48, height: 48, borderRadius: 24, backgroundColor: '#F0E9F8', alignItems: 'center', justifyContent: 'center' }}>
          <Ionicons name="person" color={colors.purple} size={24} />
        </Pressable>
      </View>

      <Panel style={{ backgroundColor: colors.purple, borderColor: colors.purple, gap: 13 }}>
        <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' }}>
          <View style={{ flex: 1 }}>
            <Text style={{ color: '#FFFFFF', fontSize: 18, fontWeight: '800' }}>Rider availability</Text>
            <Text style={{ color: '#E8DFF1', marginTop: 4 }}>
              {rider?.is_available ? 'You are visible to dispatchers' : 'You are not receiving new assignments'}
            </Text>
          </View>
          <Pressable
            accessibilityRole="switch"
            accessibilityState={{ checked: !!rider?.is_available, disabled: availability.isPending }}
            disabled={availability.isPending}
            onPress={() => availability.mutate(!rider?.is_available)}
            style={{ borderRadius: 999, paddingHorizontal: 14, paddingVertical: 10, backgroundColor: rider?.is_available ? '#E8F6EF' : '#FFFFFF' }}
          >
            <Text style={{ color: rider?.is_available ? colors.green : colors.purple, fontWeight: '800' }}>
              {availability.isPending ? 'Saving…' : rider?.is_available ? 'Available' : 'Unavailable'}
            </Text>
          </Pressable>
        </View>
        {availability.isError ? <Text style={{ color: '#FFFFFF' }}>Availability was not saved. Check your connection and retry.</Text> : null}
      </Panel>

      <View style={{ flexDirection: 'row', gap: 10 }}>
        {[
          ['Pending', counts.assigned + counts.picked + counts.transit, '#F0E9F8'],
          ['Delivered', counts.completed, '#E8F6EF'],
          ['Failed', counts.failed, '#FDECEF'],
        ].map(([label, count, background]) => (
          <Panel key={String(label)} style={{ flex: 1, padding: 12, backgroundColor: String(background), borderColor: String(background) }}>
            <Text style={{ color: colors.ink, fontSize: 22, fontWeight: '900' }}>{count}</Text>
            <Text style={{ color: colors.muted, marginTop: 3, fontSize: 12 }}>{label}</Text>
          </Panel>
        ))}
      </View>

      <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' }}>
        <Heading title="Your assignments" subtitle={`${active.length} active delivery${active.length === 1 ? '' : 'ies'}`} />
        <Pressable accessibilityRole="button" onPress={() => router.push('/(tabs)/orders')}>
          <Text style={{ color: colors.purple, fontWeight: '800' }}>View all</Text>
        </Pressable>
      </View>

      {orders.isLoading ? <Loading label="Refreshing your deliveries…" /> : null}
      {orders.isError ? <ErrorMessage message="Your assignments could not be refreshed." onRetry={() => void orders.refetch()} /> : null}
      {orders.data && active.length === 0 ? (
        <Panel><Text style={{ color: colors.muted, textAlign: 'center', lineHeight: 22 }}>No active assignments. New deliveries will appear here when they are assigned to you.</Text></Panel>
      ) : null}
      {active.slice(0, 5).map((order) => <OrderCard key={order.id} order={order} />)}
      <View style={{ height: 1 }} />
      <Pressable accessibilityRole="button" onPress={() => void orders.refetch()} style={{ alignSelf: 'center', padding: 8 }}>
        <Text style={{ color: colors.purple, fontWeight: '700' }}>{orders.isRefetching ? 'Refreshing…' : 'Refresh assignments'}</Text>
      </Pressable>
    </Page>
  )
}
