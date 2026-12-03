import { useQueryClient } from '@tanstack/react-query'
import { useRouter } from 'expo-router'
import { Alert, Text, View } from 'react-native'
import { useAuth } from '../../auth/AuthContext'
import { Heading, Page, Panel, PrimaryButton } from '../../ui/Primitives'
import { colors } from '../../ui/theme'

function Detail({ label, value }: { label: string; value?: string | null }) {
  return <View style={{ paddingVertical: 10, borderBottomWidth: 1, borderBottomColor: colors.border, gap: 4 }}><Text style={{ color: colors.muted, fontSize: 12, fontWeight: '700', textTransform: 'uppercase' }}>{label}</Text><Text style={{ color: colors.ink, fontSize: 15 }}>{value || 'Not provided'}</Text></View>
}

export default function ProfileScreen() {
  const { rider, logout } = useAuth()
  const router = useRouter()
  const queryClient = useQueryClient()
  async function signOut() {
    try {
      await logout()
      queryClient.clear()
      router.replace('/login')
    } catch {
      Alert.alert('Sign out failed', 'Your session could not be revoked. Check your connection and try again.')
    }
  }

  return (
    <Page>
      <Heading title="Your profile" subtitle="Rider account managed by Easybox" />
      <Panel>
        <Detail label="Name" value={`${rider?.first_name ?? ''} ${rider?.last_name ?? ''}`.trim()} />
        <Detail label="Phone" value={rider?.phone_number} />
        <Detail label="Email" value={rider?.email} />
        <Detail label="Account status" value={rider?.is_active ? 'Active' : 'Inactive'} />
        <Detail label="Availability" value={rider?.is_available ? 'Available' : 'Unavailable'} />
        <Detail label="Assigned vendors" value={rider?.assigned_vendors?.join(', ')} />
        <Detail label="Assigned branches" value={rider?.assigned_branches?.join(', ')} />
      </Panel>
      <Panel style={{ gap: 8 }}>
        <Text style={{ color: colors.ink, fontSize: 16, fontWeight: '800' }}>Easybox Riders</Text>
        <Text style={{ color: colors.muted, lineHeight: 21 }}>Application version 1.0.0</Text>
        <Text style={{ color: colors.muted, lineHeight: 21 }}>Your account and delivery assignments are managed by Easybox. Customer details are shown only for deliveries assigned to you.</Text>
      </Panel>
      <PrimaryButton title="Sign out" tone="light" onPress={() => void signOut()} />
    </Page>
  )
}
