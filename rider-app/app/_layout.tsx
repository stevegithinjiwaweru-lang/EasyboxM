import { useEffect } from 'react'
import { ActivityIndicator, View } from 'react-native'
import { Stack, useRouter, useSegments } from 'expo-router'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { StatusBar } from 'expo-status-bar'
import { SafeAreaProvider } from 'react-native-safe-area-context'
import { AuthProvider, useAuth } from '../auth/AuthContext'
import { colors } from '../ui/theme'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      staleTime: 15000,
      refetchOnWindowFocus: true,
    },
  },
})

function NavigationGuard() {
  const { rider, loading } = useAuth()
  const segments = useSegments()
  const router = useRouter()
  const inLogin = segments[0] === 'login'

  useEffect(() => {
    if (loading) return
    if (!rider && !inLogin) router.replace('/login')
    if (rider && inLogin) router.replace('/(tabs)')
  }, [inLogin, loading, rider, router])

  if (loading) {
    return (
      <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center', backgroundColor: colors.background }}>
        <ActivityIndicator size="large" color={colors.purple} />
      </View>
    )
  }
  return (
    <>
      <StatusBar style="dark" />
      <Stack screenOptions={{ headerShown: false, contentStyle: { backgroundColor: colors.background } }}>
        <Stack.Screen name="login" />
        <Stack.Screen name="(tabs)" />
        <Stack.Screen name="order/[id]" options={{ headerShown: true, title: 'Order details' }} />
        <Stack.Screen name="order/[id]/proof" options={{ headerShown: true, title: 'Delivery confirmation' }} />
      </Stack>
    </>
  )
}

export default function RootLayout() {
  return (
    <QueryClientProvider client={queryClient}>
      <SafeAreaProvider>
        <AuthProvider>
          <NavigationGuard />
        </AuthProvider>
      </SafeAreaProvider>
    </QueryClientProvider>
  )
}
