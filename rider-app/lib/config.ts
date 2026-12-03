import Constants from 'expo-constants'

export const API_BASE_URL =
  (process.env.EXPO_PUBLIC_API_BASE_URL ||
    Constants.expoConfig?.extra?.apiBaseUrl ||
    '').replace(/\/$/, '')

export const TOKEN_STORAGE_KEY = 'easybox.rider.auth.token'
