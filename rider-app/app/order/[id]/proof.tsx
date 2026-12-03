import { useState } from 'react'
import { Image, Pressable, Text, TextInput, View } from 'react-native'
import { useLocalSearchParams, useRouter } from 'expo-router'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import * as ImagePicker from 'expo-image-picker'
import * as Location from 'expo-location'
import { submitDelivery } from '../../../lib/orders'
import { ErrorMessage, Page, Panel, PrimaryButton } from '../../../ui/Primitives'
import { NetworkStatus } from '../../../ui/NetworkStatus'
import { colors } from '../../../ui/theme'

const reasons = [
  ['CUSTOMER_UNAVAILABLE', 'Customer unavailable'],
  ['CUSTOMER_UNREACHABLE', 'Customer unreachable'],
  ['INCORRECT_ADDRESS', 'Incorrect address'],
  ['CUSTOMER_REJECTED', 'Customer rejected order'],
  ['LOCATION_INACCESSIBLE', 'Location inaccessible'],
  ['OTHER', 'Other'],
] as const

export default function ProofScreen() {
  const { id, outcome } = useLocalSearchParams<{ id: string; outcome?: string }>()
  const failed = outcome === 'FAILED'
  const router = useRouter()
  const queryClient = useQueryClient()
  const [photo, setPhoto] = useState<string>()
  const [customerName, setCustomerName] = useState('')
  const [comments, setComments] = useState('')
  const [failureReason, setFailureReason] = useState<string>()
  const [location, setLocation] = useState<Location.LocationObjectCoords>()
  const [error, setError] = useState('')
  const mutation = useMutation({
    mutationFn: () => submitDelivery(id, {
      status: failed ? 'FAILED' : 'DELIVERED',
      photoUri: photo,
      customerName: customerName.trim(),
      comments: comments.trim(),
      failureReason,
      latitude: location?.latitude,
      longitude: location?.longitude,
    }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['rider'] })
      router.replace(`/order/${id}`)
    },
    onError: () => setError('The server did not confirm this update. Your order remains in progress. Check your connection and retry.'),
  })

  async function takePhoto() {
    setError('')
    const permission = await ImagePicker.requestCameraPermissionsAsync()
    if (!permission.granted) {
      setError('Camera permission is needed to capture delivery evidence. You can enable it in Android Settings.')
      return
    }
    const result = await ImagePicker.launchCameraAsync({ mediaTypes: ['images'], quality: 0.75, allowsEditing: true })
    if (!result.canceled) setPhoto(result.assets[0].uri)
  }

  async function captureLocation() {
    setError('')
    const permission = await Location.requestForegroundPermissionsAsync()
    if (!permission.granted) {
      setError('Location permission was not granted. You can still submit without delivery coordinates.')
      return
    }
    try {
      const current = await Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.Balanced })
      setLocation(current.coords)
    } catch {
      setError('Could not get a location fix. You can retry or continue without coordinates.')
    }
  }

  function submit() {
    if (!failed && !photo) {
      setError('Capture a delivery photo before confirming this delivery.')
      return
    }
    if (failed && !failureReason) {
      setError('Choose a reason for the failed delivery.')
      return
    }
    if (failed && failureReason === 'OTHER' && !comments.trim()) {
      setError('Explain the reason when selecting Other.')
      return
    }
    setError('')
    mutation.mutate()
  }

  return (
    <Page>
      <NetworkStatus />
      <Text style={{ color: colors.ink, fontSize: 24, fontWeight: '900' }}>{failed ? 'Report failed delivery' : 'Confirm delivery'}</Text>
      <Text style={{ color: colors.muted, lineHeight: 22 }}>
        {failed ? 'Choose the reason and add useful context for dispatch.' : 'Capture proof before submitting. The delivery is complete only after Easybox confirms it.'}
      </Text>
      {!failed ? (
        <Panel style={{ gap: 12 }}>
          <Text style={{ color: colors.ink, fontSize: 16, fontWeight: '800' }}>Delivery photo (required)</Text>
          {photo ? <Image source={{ uri: photo }} resizeMode="cover" style={{ height: 220, borderRadius: 14 }} /> : null}
          <PrimaryButton title={photo ? 'Retake photo' : 'Take delivery photo'} onPress={() => void takePhoto()} tone="light" />
        </Panel>
      ) : (
        <Panel style={{ gap: 10 }}>
          <Text style={{ color: colors.ink, fontWeight: '800' }}>Reason</Text>
          {reasons.map(([value, label]) => {
            const selected = failureReason === value
            return (
              <Pressable key={value} accessibilityRole="radio" accessibilityState={{ checked: selected }} onPress={() => setFailureReason(value)} style={{ borderWidth: 1, borderColor: selected ? colors.purple : colors.border, borderRadius: 12, padding: 13, backgroundColor: selected ? '#F6F0FB' : colors.surface }}>
                <Text style={{ color: selected ? colors.purple : colors.ink, fontWeight: selected ? '800' : '500' }}>{label}</Text>
              </Pressable>
            )
          })}
        </Panel>
      )}
      <View style={{ gap: 8 }}>
        <Text style={{ color: colors.ink, fontWeight: '700' }}>Customer name (optional)</Text>
        <TextInput value={customerName} onChangeText={setCustomerName} placeholder="Name of recipient" style={{ borderWidth: 1, borderColor: colors.border, borderRadius: 13, padding: 14, color: colors.ink, backgroundColor: colors.surface }} />
      </View>
      <View style={{ gap: 8 }}>
        <Text style={{ color: colors.ink, fontWeight: '700' }}>{failureReason === 'OTHER' ? 'Explain what happened' : 'Comments (optional)'}</Text>
        <TextInput value={comments} onChangeText={setComments} placeholder="Add delivery notes" multiline textAlignVertical="top" style={{ minHeight: 92, borderWidth: 1, borderColor: colors.border, borderRadius: 13, padding: 14, color: colors.ink, backgroundColor: colors.surface }} />
      </View>
      <Panel style={{ gap: 10 }}>
        <Text style={{ color: colors.ink, fontWeight: '800' }}>Delivery location (optional)</Text>
        <Text style={{ color: colors.muted, lineHeight: 20 }}>Location is requested only when you tap below and is attached to this delivery confirmation.</Text>
        <PrimaryButton title={location ? 'Location captured' : 'Capture current location'} onPress={() => void captureLocation()} tone="light" />
      </Panel>
      {error ? <ErrorMessage message={error} /> : null}
      <PrimaryButton title={failed ? 'Submit failure report' : 'Submit delivery proof'} onPress={submit} busy={mutation.isPending} />
      <Text style={{ color: colors.muted, textAlign: 'center', lineHeight: 20 }}>Do not leave this screen until the server confirms the submission.</Text>
    </Page>
  )
}
