import * as SecureStore from 'expo-secure-store'
import { TOKEN_STORAGE_KEY } from './config'

let activeToken: string | null = null

export async function restoreToken() {
  activeToken = await SecureStore.getItemAsync(TOKEN_STORAGE_KEY)
  return activeToken
}

export function getToken() {
  return activeToken
}

export async function saveToken(token: string) {
  await SecureStore.setItemAsync(TOKEN_STORAGE_KEY, token)
  activeToken = token
}

export async function clearToken() {
  activeToken = null
  await SecureStore.deleteItemAsync(TOKEN_STORAGE_KEY)
}
