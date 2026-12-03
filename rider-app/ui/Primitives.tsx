import type { PropsWithChildren } from 'react'
import { ActivityIndicator, Pressable, ScrollView, Text, View } from 'react-native'
import { SafeAreaView } from 'react-native-safe-area-context'
import { colors } from './theme'

export function Page({ children }: PropsWithChildren) {
  return (
    <SafeAreaView style={{ flex: 1, backgroundColor: colors.background }} edges={['top']}>
      <ScrollView contentContainerStyle={{ padding: 18, paddingBottom: 32, gap: 16 }} keyboardShouldPersistTaps="handled">
        {children}
      </ScrollView>
    </SafeAreaView>
  )
}

export function Panel({ children, style }: PropsWithChildren<{ style?: object }>) {
  return (
    <View style={[{
      backgroundColor: colors.surface,
      borderColor: colors.border,
      borderWidth: 1,
      borderRadius: 18,
      padding: 16,
    }, style]}>
      {children}
    </View>
  )
}

export function PrimaryButton({
  title,
  onPress,
  disabled,
  busy,
  tone = 'primary',
}: {
  title: string
  onPress: () => void
  disabled?: boolean
  busy?: boolean
  tone?: 'primary' | 'light' | 'danger'
}) {
  const backgroundColor = tone === 'danger' ? colors.red : tone === 'light' ? '#F0E9F8' : colors.purple
  const color = tone === 'light' ? colors.purple : colors.surface
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ disabled: !!disabled || !!busy }}
      disabled={disabled || busy}
      onPress={onPress}
      style={({ pressed }) => ({
        minHeight: 52,
        borderRadius: 15,
        paddingHorizontal: 18,
        alignItems: 'center',
        justifyContent: 'center',
        backgroundColor: disabled || busy ? '#C9C1D2' : backgroundColor,
        opacity: pressed ? 0.88 : 1,
      })}
    >
      {busy ? <ActivityIndicator color={color} /> : <Text style={{ color, fontSize: 16, fontWeight: '700' }}>{title}</Text>}
    </Pressable>
  )
}

export function ErrorMessage({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <Panel style={{ borderColor: '#F3CDD2', gap: 10 }}>
      <Text style={{ color: colors.red, fontWeight: '700' }}>Could not load this information</Text>
      <Text style={{ color: colors.ink, lineHeight: 21 }}>{message}</Text>
      {onRetry ? (
        <Pressable accessibilityRole="button" onPress={onRetry} style={{ paddingVertical: 8 }}>
          <Text style={{ color: colors.purple, fontWeight: '700' }}>Try again</Text>
        </Pressable>
      ) : null}
    </Panel>
  )
}

export function Loading({ label = 'Loading…' }: { label?: string }) {
  return (
    <View style={{ minHeight: 160, alignItems: 'center', justifyContent: 'center', gap: 10 }}>
      <ActivityIndicator size="large" color={colors.purple} />
      <Text style={{ color: colors.muted }}>{label}</Text>
    </View>
  )
}

export function Heading({ title, subtitle }: { title: string; subtitle?: string }) {
  return (
    <View style={{ gap: 4 }}>
      <Text style={{ color: colors.ink, fontSize: 24, fontWeight: '800' }}>{title}</Text>
      {subtitle ? <Text style={{ color: colors.muted, fontSize: 14 }}>{subtitle}</Text> : null}
    </View>
  )
}
