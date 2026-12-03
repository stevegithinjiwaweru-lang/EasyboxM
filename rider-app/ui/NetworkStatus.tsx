import { useNetInfo } from '@react-native-community/netinfo'
import { Text, View } from 'react-native'
import { colors } from './theme'

export function NetworkStatus() {
  const { isConnected, isInternetReachable } = useNetInfo()
  const offline = isConnected === false || isInternetReachable === false
  if (!offline) return null
  return (
    <View style={{ backgroundColor: '#FFF3E4', borderRadius: 12, padding: 10 }}>
      <Text style={{ color: '#8D4B08', fontWeight: '700' }}>You’re offline. Changes need a connection to sync.</Text>
    </View>
  )
}
