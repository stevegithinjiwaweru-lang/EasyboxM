import { useQuery } from '@tanstack/react-query'
import { Text, View } from 'react-native'
import { fetchOrders, isActiveOrder } from '../../lib/orders'
import { OrderCard } from '../../ui/OrderCard'
import { ErrorMessage, Heading, Loading, Page, Panel } from '../../ui/Primitives'
import { NetworkStatus } from '../../ui/NetworkStatus'
import { colors } from '../../ui/theme'

export default function OrdersScreen() {
  const query = useQuery({ queryKey: ['rider', 'orders'], queryFn: fetchOrders, refetchInterval: 30000 })
  const orders = (query.data ?? []).filter(isActiveOrder)
  const grouped = orders.reduce<Record<string, typeof orders>>((groups, order) => {
    const vendor = order.vendor_name || 'Other assignments'
    groups[vendor] = [...(groups[vendor] ?? []), order]
    return groups
  }, {})

  return (
    <Page>
      <NetworkStatus />
      <Heading title="Deliveries" subtitle="Your assigned orders across all Easybox vendors" />
      {query.isLoading ? <Loading label="Loading assignments…" /> : null}
      {query.isError ? <ErrorMessage message="Assignments could not be refreshed." onRetry={() => void query.refetch()} /> : null}
      {query.data && !orders.length ? <Panel><Text style={{ textAlign: 'center', color: colors.muted }}>No active deliveries assigned to you.</Text></Panel> : null}
      {Object.entries(grouped).map(([vendor, items]) => (
        <View key={vendor} style={{ gap: 10 }}>
          <Text style={{ color: colors.purple, fontSize: 15, fontWeight: '900', letterSpacing: 0.5 }}>{vendor.toUpperCase()}</Text>
          {items.map((order) => <OrderCard key={order.id} order={order} />)}
        </View>
      ))}
    </Page>
  )
}
