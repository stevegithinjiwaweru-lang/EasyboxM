import { useState } from 'react'
import { Image, KeyboardAvoidingView, Platform, Text, TextInput, View } from 'react-native'
import { useRouter } from 'expo-router'
import { isAxiosError } from 'axios'
import { api } from '../lib/api'
import { colors } from '../ui/theme'
import { PrimaryButton } from '../ui/Primitives'
import { useAuth } from '../auth/AuthContext'

function messageFor(error: unknown) {
  if (!isAxiosError(error)) return error instanceof Error ? error.message : 'Unable to sign in.'
  if (!error.response) return 'No connection to Easybox. Check your network and try again.'
  if (error.response.status === 401 || error.response.status === 400) {
    return 'The phone number or password is not correct, or this account is inactive.'
  }
  return (error.response.data as { detail?: string })?.detail || 'Sign in failed. Please try again.'
}

export default function LoginScreen() {
  const { login, retrySession, sessionError } = useAuth()
  const router = useRouter()
  const [phone, setPhone] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit() {
    setError('')
    setBusy(true)
    try {
      await login(phone, password)
      router.replace('/(tabs)')
    } catch (reason) {
      setError(messageFor(reason))
    } finally {
      setBusy(false)
    }
  }

  return (
    <KeyboardAvoidingView style={{ flex: 1, backgroundColor: colors.surface }} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      <View style={{ flex: 1, paddingHorizontal: 28, paddingTop: 62, paddingBottom: 28, justifyContent: 'center', gap: 24 }}>
        <View style={{ alignItems: 'center', gap: 14, marginBottom: 20 }}>
          <Image source={require('../assets/easybox-logo.png')} resizeMode="contain" style={{ width: 112, height: 112 }} />
          <Text style={{ color: colors.purpleDark, fontSize: 28, fontWeight: '900' }}>Easybox Riders</Text>
          <Text style={{ color: colors.muted, fontSize: 16, textAlign: 'center' }}>Sign in to manage your deliveries</Text>
        </View>
        <View style={{ gap: 8 }}>
          <Text style={{ color: colors.ink, fontWeight: '700' }}>Registered phone number</Text>
          <TextInput
            accessibilityLabel="Registered phone number"
            autoComplete="tel"
            keyboardType="phone-pad"
            onChangeText={setPhone}
            placeholder="e.g. 0712 345 678"
            value={phone}
            style={{ borderWidth: 1, borderColor: colors.border, borderRadius: 14, paddingHorizontal: 16, minHeight: 54, fontSize: 16, color: colors.ink }}
          />
        </View>
        <View style={{ gap: 8 }}>
          <Text style={{ color: colors.ink, fontWeight: '700' }}>Password</Text>
          <TextInput
            accessibilityLabel="Password"
            autoComplete="password"
            onChangeText={setPassword}
            onSubmitEditing={() => void submit()}
            placeholder="Enter your password"
            secureTextEntry
            value={password}
            style={{ borderWidth: 1, borderColor: colors.border, borderRadius: 14, paddingHorizontal: 16, minHeight: 54, fontSize: 16, color: colors.ink }}
          />
        </View>
        {error ? <Text accessibilityRole="alert" style={{ color: colors.red, lineHeight: 21 }}>{error}</Text> : null}
        {sessionError ? (
          <View style={{ gap: 8 }}>
            <Text accessibilityRole="alert" style={{ color: colors.orange, lineHeight: 21 }}>{sessionError}</Text>
            <Text accessibilityRole="button" onPress={() => void retrySession()} style={{ color: colors.purple, fontWeight: '800' }}>Retry saved session</Text>
          </View>
        ) : null}
        <PrimaryButton title="Sign in" onPress={() => void submit()} busy={busy} disabled={!phone.trim() || !password} />
        <Text style={{ color: colors.muted, textAlign: 'center', lineHeight: 20 }}>
          Rider accounts are created by Easybox administrators. Contact your dispatcher if you need access.
        </Text>
      </View>
    </KeyboardAvoidingView>
  )
}
