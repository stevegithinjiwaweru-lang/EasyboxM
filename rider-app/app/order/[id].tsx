import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useLocalSearchParams, useRouter } from 'expo-router'
import { Linking, Pressable, Text, View } from 'react-native'
import { fetchOrder, updateDelivery } from '../../lib/orders'
import { ErrorMessage, Heading, Loading, Page, Panel, PrimaryButton } from '../../ui/Primitives'
import { StatusPill } from '../../ui/StatusPill'
import { NetworkStatus } from '../../ui/NetworkStatus'
import { colors } from '../../ui/theme'
import type { OrderStatus } from '../../lib/types'

const nextStep: Partial<Record<OrderStatus, { status: 'ACCEPTED' | 'PICKED_UP' | 'IN_TRANSIT'; title: string }>> = {
  ASSIGNED: { status: 'ACCEPTED', title: 'Accept assignment' },
  ACCEPTED: { status: 'PICKED_UP', title: 'Confirm pickup' },
  PICKED_UP: { status: 'IN_TRANSIT', title: 'Start delivery' },
}

function Info({ label, value, action }: { label: string; value?: string | null; action?: () => void }) {
  if (!value) return null
  const content = <><Text style={{ color: colors.muted, fontSize: 12, fontWeight: '700', textTransform: 'uppercase' }}>{label}</Text><Text style={{ color: action ? colors.purple : colors.ink, fontSize: 15, lineHeight: 21, fontWeight: action ? '700' : '500', marginTop: 4 }}>{value}</Text></>
  return (
    <View style={{ paddingVertical: 11, borderBottomWidth: 1, borderBottomColor: colors.border }}>
      {action ? <Pressable accessibilityRole="button" onPress={action}>{content}</Pressable> : content}
    </View>
  )
}

export default function OrderDetailScreen() {
  const { id } = useLocalSearchParams<{ id: string }>()
  const router = useRouter()
  const queryClient = useQueryClient()
  const query = useQuery({ queryKey: ['rider', 'order', id], queryFn: () => fetchOrder(id), enabled: !!id })
  const update = useMutation({
    mutationFn: (status: 'ACCEPTED' | 'PICKED_UP' | 'IN_TRANSIT') => updateDelivery(id, status),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['rider'] })
    },
  })
  const order = query.data
  const step = order ? nextStep[order.status] : undefined

  if (query.isLoading) return <Page><Loading label="Loading order details…" /></Page>
  if (query.isError || !order) return <Page><ErrorMessage message="This assignment could not be opened." onRetry={() => void query.refetch()} /></Page>

  const phone = order.customer_phone.replace(/[^\d+]/g, '')
  const call = () => void Linking.openURL(`tel:${phone}`)
  const whatsapp = () => void Linking.openURL(`https://wa.me/${phone.replace(/\D/g, '')}`)
  const navigate = () => void Linking.openURL(`https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(`${order.delivery_address}, ${order.delivery_area}`)}`)

  return (
    <Page>
      <NetworkStatus />
      <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' }}>
        <Heading title={order.order_number} subtitle={order.vendor_name} />
        <StatusPill status={order.status} />
      </View>
      <Panel style={{ gap: 2 }}>
        <Info label="Branch / store" value={order.branch_name || order.store_collection_point || undefined} />
        <Info label="Customer" value={order.customer_name} />
        <Info label="Phone" value={order.customer_phone} action={call} />
        <Info label="Delivery address" value={`${order.delivery_address}, ${order.delivery_area}`} />
        <Info label="Delivery instructions" value={order.delivery_instructions || 'No special instructions'} />
        <Info label="Assigned" value={new Date(order.created_at).toLocaleString()} />
      </Panel>
      <View style={{ flexDirection: 'row', gap: 10 }}>
        <Pressable accessibilityRole="button" onPress={call} style={{ flex: 1, minHeight: 48, borderRadius: 13, backgroundColor: '#F0E9F8', justifyContent: 'center', alignItems: 'center' }}>
          <Text style={{ color: colors.purple, fontWeight: '800' }}>Call customer</Text>
        </Pressable>
        <Pressable accessibilityRole="button" onPress={whatsapp} style={{ flex: 1, minHeight: 48, borderRadius: 13, backgroundColor: '#E8F6EF', justifyContent: 'center', alignItems: 'center' }}>
          <Text style={{ color: colors.green, fontWeight: '800' }}>WhatsApp</Text>
        </Pressable>
      </View>
      <PrimaryButton title="Navigate to destination" onPress={navigate} tone="light" />
      {step ? <PrimaryButton title={step.title} busy={update.isPending} onPress={() => update.mutate(step.status)} /> : null}
      {update.isError ? <Text accessibilityRole="alert" style={{ color: colors.red }}>The update was not confirmed. Refresh the order before trying again.</Text> : null}
      {order.status === 'IN_TRANSIT' ? <PrimaryButton title="Complete delivery" onPress={() => router.push(`/order/${id}/proof`)} /> : null}
      {order.status === 'IN_TRANSIT' ? <PrimaryButton title="Report failed delivery" tone="danger" onPress={() => router.push({ pathname: `/order/${id}/proof`, params: { outcome: 'FAILED' } })} /> : null}
    </Page>
  )
}
