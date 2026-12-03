import { useMemo, useState } from 'react'
import { Pressable, Text, View } from 'react-native'
import { useQuery } from '@tanstack/react-query'
import { useRouter } from 'expo-router'
import { fetchHistory } from '../../lib/orders'
import type { Order } from '../../lib/types'
import { ErrorMessage, Heading, Loading, Page, Panel } from '../../ui/Primitives'
import { NetworkStatus } from '../../ui/NetworkStatus'
import { colors } from '../../ui/theme'
import { StatusPill } from '../../ui/StatusPill'

const ranges = ['Today', 'Yesterday', '7 days', '30 days'] as const
type Range = typeof ranges[number]

function startFor(range: Range) {
  const date = new Date()
  if (range === 'Yesterday') date.setDate(date.getDate() - 1)
  if (range === '7 days') date.setDate(date.getDate() - 6)
  if (range === '30 days') date.setDate(date.getDate() - 29)
  return date
}

function matchesRange(order: Order, range: Range) {
  if (!order.completed_at) return false
  const completed = new Date(order.completed_at)
  const start = startFor(range)
  if (range === 'Yesterday') return completed.toDateString() === start.toDateString()
  return completed >= new Date(start.setHours(0, 0, 0, 0))
}

export default function HistoryScreen() {
  const router = useRouter()
  const [range, setRange] = useState<Range>('7 days')
  const [vendor, setVendor] = useState<string>()
  const [outcome, setOutcome] = useState<'DELIVERED' | 'FAILED' | undefined>()
  const query = useQuery({ queryKey: ['rider', 'history'], queryFn: fetchHistory })
  const history = query.data ?? []
  const vendors = useMemo(() => [...new Set(history.map((order) => order.vendor_name).filter(Boolean))], [history])
  const filtered = history.filter((order) =>
    matchesRange(order, range) &&
    (!vendor || order.vendor_name === vendor) &&
    (!outcome || order.status === outcome),
  )

  return (
    <Page>
      <NetworkStatus />
      <Heading title="Delivery history" subtitle="Completed and failed orders" />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
        {ranges.map((item) => {
          const selected = item === range
          return <Pressable key={item} onPress={() => setRange(item)} style={{ borderRadius: 999, backgroundColor: selected ? colors.purple : '#FFFFFF', borderWidth: 1, borderColor: selected ? colors.purple : colors.border, paddingVertical: 9, paddingHorizontal: 13 }}><Text style={{ color: selected ? '#FFFFFF' : colors.ink, fontWeight: '700' }}>{item}</Text></Pressable>
        })}
      </View>
      {vendors.length > 1 ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{['All vendors', ...vendors].map((item) => {
        const selected = item === (vendor || 'All vendors')
        return <Pressable key={item} onPress={() => setVendor(item === 'All vendors' ? undefined : item)} style={{ borderRadius: 999, backgroundColor: selected ? '#F0E9F8' : '#FFFFFF', paddingVertical: 8, paddingHorizontal: 12 }}><Text style={{ color: selected ? colors.purple : colors.muted, fontWeight: '700' }}>{item}</Text></Pressable>
      })}</View> : null}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
        {(['All outcomes', 'DELIVERED', 'FAILED'] as const).map((item) => {
          const value = item === 'All outcomes' ? undefined : item
          const selected = value === outcome
          return <Pressable key={item} accessibilityRole="button" onPress={() => setOutcome(value)} style={{ borderRadius: 999, backgroundColor: selected ? '#F0E9F8' : '#FFFFFF', paddingVertical: 8, paddingHorizontal: 12 }}><Text style={{ color: selected ? colors.purple : colors.muted, fontWeight: '700' }}>{item === 'DELIVERED' ? 'Delivered' : item === 'FAILED' ? 'Failed' : item}</Text></Pressable>
        })}
      </View>
      {query.isLoading ? <Loading label="Loading history…" /> : null}
      {query.isError ? <ErrorMessage message="Delivery history could not be loaded." onRetry={() => void query.refetch()} /> : null}
      {query.data && !filtered.length ? <Panel><Text style={{ color: colors.muted, textAlign: 'center' }}>No deliveries match this date range.</Text></Panel> : null}
      {filtered.map((order) => (
        <Pressable key={order.id} accessibilityRole="button" onPress={() => router.push(`/order/${order.id}`)}>
          <Panel style={{ gap: 10 }}>
            <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
              <View style={{ flex: 1 }}>
                <Text style={{ color: colors.purple, fontWeight: '800' }}>{order.vendor_name || 'Easybox vendor'}</Text>
                <Text style={{ color: colors.ink, fontSize: 16, fontWeight: '800', marginTop: 4 }}>{order.order_number}</Text>
              </View>
              <StatusPill status={order.status} />
            </View>
            <Text style={{ color: colors.ink }}>{order.customer_name}</Text>
            <Text style={{ color: colors.muted, fontSize: 12 }}>{order.completed_at ? new Date(order.completed_at).toLocaleString() : ''}</Text>
          </Panel>
        </Pressable>
      ))}
    </Page>
  )
}
