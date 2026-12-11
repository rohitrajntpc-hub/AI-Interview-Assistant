import { isAxiosError } from 'axios'
import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { refresh, type Profile } from '../services/api'

type AuthContext = { user: Profile | null; loading: boolean; connectionError: boolean; retry: () => void; setUser: (user: Profile | null) => void }
const Auth = createContext<AuthContext | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, updateUser] = useState<Profile | null>(null)
  const [loading, setLoading] = useState(true)
  const [connectionError, setConnectionError] = useState(false)
  const [attempt, setAttempt] = useState(0)
  const queryClient = useQueryClient()

  function setUser(next: Profile | null) {
    if (next?.id !== user?.id) queryClient.clear()
    updateUser(next)
  }

  useEffect(() => {
    let active = true
    setLoading(true)
    setConnectionError(false)
    refresh().then(
      info => { if (active) updateUser(info.user) },
      error => { if (active) setConnectionError(!isAxiosError(error) || error.response?.status !== 401) },
    ).finally(() => { if (active) setLoading(false) })
    const expire = () => { queryClient.clear(); updateUser(null) }
    window.addEventListener('session-expired', expire)
    return () => { active = false; window.removeEventListener('session-expired', expire) }
  }, [attempt, queryClient])

  useEffect(() => {
    document.documentElement.dataset.theme = user?.theme ?? 'light'
  }, [user?.theme])

  return <Auth.Provider value={{ user, loading, connectionError, setUser, retry: () => setAttempt(value => value + 1) }}>{children}</Auth.Provider>
}

export function useAuth() {
  const state = useContext(Auth)
  if (!state) throw new Error('Missing AuthProvider')
  return state
}
