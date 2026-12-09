import axios from 'axios'
import type { PersonaPreference } from './personas'
import type { VoiceSettings } from './voice'

export type Profile = VoiceSettings & { id: string; name: string; email: string; default_interviewer_persona: PersonaPreference; theme: 'light' | 'dark' | 'system' }
export type AuthResult = { access_token: string; user: Profile }
const baseURL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'
const cookieApi = axios.create({ baseURL, withCredentials: true, timeout: 60000 })
export const api = axios.create({ baseURL, withCredentials: true, timeout: 60000 })
let token: string | undefined
let refreshPromise: Promise<AuthResult> | undefined
export const setToken = (value?: string) => { token = value }

export function refresh() {
  refreshPromise ??= cookieApi.post<AuthResult>('/auth/refresh')
    .then(({ data }) => { setToken(data.access_token); return data })
    .finally(() => { refreshPromise = undefined })
  return refreshPromise
}

api.interceptors.request.use(config => {
  if (token) config.headers.Authorization = 'Bearer ' + token
  return config
})
api.interceptors.response.use(response => response, async error => {
  const request = error.config as (typeof error.config & { retried?: boolean }) | undefined
  if (error.response?.status !== 401 || !request || request.retried) throw error
  request.retried = true
  try {
    await refresh()
  } catch (refreshError) {
    if (axios.isAxiosError(refreshError) && refreshError.response?.status === 401) {
      setToken()
      window.dispatchEvent(new Event('session-expired'))
    }
    throw refreshError
  }
  return api.request(request)
})

export function signIn(mode: 'login' | 'register', values: { email: string; password: string; name?: string }) {
  return cookieApi.post<AuthResult>('/auth/' + mode, values).then(({ data }) => {
    setToken(data.access_token)
    return data.user
  })
}
export const signOut = () => cookieApi.post('/auth/logout').then(() => setToken())

export function errorText(error: unknown) {
  if (axios.isAxiosError(error)) {
    const detail: unknown = error.response?.data?.detail
    if (typeof detail === 'string') return detail
    if (Array.isArray(detail) && typeof detail[0]?.msg === 'string') return detail[0].msg
    return error.response ? 'The request failed. Please try again.' : 'Unable to reach the server. Check your connection and retry.'
  }
  return error instanceof Error ? error.message : 'Something went wrong.'
}
