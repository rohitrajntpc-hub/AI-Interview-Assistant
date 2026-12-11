import axios, { type InternalAxiosRequestConfig } from 'axios'
import type { PersonaPreference } from './personas'
import type { VoiceSettings } from './voice'

export type Profile = VoiceSettings & { id: string; name: string; email: string; default_interviewer_persona: PersonaPreference; theme: 'light' | 'dark' | 'system' }
export type AuthResult = { access_token: string; user: Profile }
type ApiRequest = InternalAxiosRequestConfig & { sessionVersion?: number; retried?: boolean }
const baseURL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'
const cookieApi = axios.create({ baseURL, withCredentials: true, timeout: 60000 })
export const api = axios.create({ baseURL, withCredentials: true, timeout: 60000 })
let token: string | undefined
let sessionVersion = 0
let signingOut = false
let refreshPromise: Promise<AuthResult> | undefined

export function setToken(value?: string) {
  token = value
  sessionVersion++
}

function confirmSession(version: number | undefined) {
  if (version !== sessionVersion || signingOut) throw new Error('The session changed. Please try again.')
}

export function refresh(): Promise<AuthResult> {
  if (signingOut) return Promise.reject(new Error('The session is closing.'))
  if (refreshPromise) return refreshPromise
  const version = sessionVersion
  const flight = cookieApi.post<AuthResult>('/auth/refresh')
    .then(({ data }) => {
      confirmSession(version)
      token = data.access_token
      return data
    })
    .finally(() => { if (refreshPromise === flight) refreshPromise = undefined })
  refreshPromise = flight
  return flight
}

api.interceptors.request.use((request: ApiRequest) => {
  request.sessionVersion ??= sessionVersion
  confirmSession(request.sessionVersion)
  if (token) request.headers.Authorization = 'Bearer ' + token
  return request
})
api.interceptors.response.use(response => {
  const request: ApiRequest = response.config
  confirmSession(request.sessionVersion)
  return response
}, async (error: unknown) => {
  if (!axios.isAxiosError(error)) throw error
  const request: ApiRequest | undefined = error.config
  if (error.response?.status !== 401 || !request || request.retried) throw error
  confirmSession(request.sessionVersion)
  request.retried = true
  try {
    if (!token || request.headers.get('Authorization') === 'Bearer ' + token) await refresh()
  } catch (refreshError) {
    if (request.sessionVersion === sessionVersion && !signingOut
        && axios.isAxiosError(refreshError) && refreshError.response?.status === 401) {
      setToken()
      window.dispatchEvent(new Event('session-expired'))
    }
    throw refreshError
  }
  confirmSession(request.sessionVersion)
  return api.request(request)
})

export async function registerAccount(values: { email: string; password: string; name: string }) {
  const { data } = await cookieApi.post<{ message: string }>('/auth/register', values)
  return data.message
}

export async function signIn(values: { email: string; password: string }) {
  const { data } = await cookieApi.post<AuthResult>('/auth/login', values)
  setToken(data.access_token)
  return data.user
}

export async function signOut() {
  signingOut = true
  try {
    // Wait for the rotating cookie so logout revokes the newly issued session.
    await refreshPromise?.catch(() => undefined)
    await cookieApi.post('/auth/logout')
    setToken()
  } finally { signingOut = false }
}

function issueText(value: unknown) {
  if (typeof value !== 'object' || value === null || !('msg' in value) || typeof value.msg !== 'string') return undefined
  const path = 'loc' in value && Array.isArray(value.loc) ? value.loc.at(-1) : undefined
  return typeof path === 'string' && path !== 'body' ? path.replaceAll('_', ' ') + ' — ' + value.msg : value.msg
}

export function errorText(error: unknown) {
  if (axios.isAxiosError<{ detail?: unknown }>(error)) {
    const detail = error.response?.data?.detail
    if (typeof detail === 'string') return detail
    if (Array.isArray(detail)) {
      const message = detail.map(issueText).find(Boolean)
      if (message) return message
    }
    return error.response ? 'The request failed. Please try again.' : 'Unable to reach the server. Check your connection and retry.'
  }
  return error instanceof Error ? error.message : 'Something went wrong.'
}
