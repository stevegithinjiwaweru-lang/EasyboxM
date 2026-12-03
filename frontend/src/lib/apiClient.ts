import axios from 'axios'

const baseURL = import.meta.env.VITE_API_BASE_URL?.replace(/\/$/, '') || '/api'
const publicAuthEndpoints = new Set([
  '/auth/login/',
  '/auth/verify-otp/',
  '/auth/resend-otp/',
])

export const apiClient = axios.create({
  baseURL,
  headers: { 'Content-Type': 'application/json' },
  timeout: 15000,
})

apiClient.interceptors.request.use((config) => {
  const token = localStorage.getItem('easybox.auth.token')
  if (token && !publicAuthEndpoints.has(config.url ?? '')) {
    config.headers.Authorization = `Token ${token}`
  }
  return config
})

apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401 && !publicAuthEndpoints.has(error.config?.url ?? '')) {
      localStorage.removeItem('easybox.auth.token')
      window.dispatchEvent(new Event('easybox:unauthorized'))
    }
    return Promise.reject(error)
  },
)
