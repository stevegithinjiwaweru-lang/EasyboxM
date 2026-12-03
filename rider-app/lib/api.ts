import axios from 'axios'
import { API_BASE_URL } from './config'
import { getToken } from './token'

export const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 20000,
})

let unauthorizedHandler: (() => void) | null = null

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if ([401, 403].includes(error.response?.status)) unauthorizedHandler?.()
    return Promise.reject(error)
  },
)

api.interceptors.request.use((config) => {
  if (!API_BASE_URL) {
    return Promise.reject(new Error('Set EXPO_PUBLIC_API_BASE_URL to the Easybox API origin.'))
  }
  const token = getToken()
  if (token) config.headers.Authorization = `Token ${token}`
  return config
})

export function setUnauthorizedHandler(handler: (() => void) | null) {
  unauthorizedHandler = handler
}
