import { useState, type FormEvent } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { Brand, ErrorBox } from '../components/UI'
import { useAuth } from '../context/Auth'
import { errorText, registerAccount, signIn } from '../services/api'

export function returnPath(state: unknown) {
  if (typeof state !== 'object' || state === null || !('returnTo' in state) || typeof state.returnTo !== 'string') return '/dashboard'
  const value = state.returnTo
  if (!value.startsWith('/') || value.startsWith('//') || value.includes('\\')) return '/dashboard'
  const resolved = new URL(value, window.location.origin)
  if (resolved.origin !== window.location.origin || ['/login', '/register'].includes(resolved.pathname)) return '/dashboard'
  return resolved.pathname + resolved.search + resolved.hash
}

export function SignIn({ mode }: { mode: 'login' | 'register' }) {
  const register = mode === 'register'
  const { setUser } = useAuth()
  const navigate = useNavigate()
  const state: unknown = useLocation().state
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    setPending(true)
    setError('')
    try {
      const values = { email: String(data.get('email')), password: String(data.get('password')) }
      if (register) {
        setNotice(await registerAccount({ ...values, name: String(data.get('name')) }))
        return
      }
      const user = await signIn(values)
      setUser(user)
      navigate(returnPath(state), { replace: true })
    } catch (err) { setError(errorText(err)) }
    finally { setPending(false) }
  }

  return <main className="auth-page">
    <section className="card auth-card"><Brand /><h1>{register ? 'Create your account' : 'Welcome back'}</h1>
      <p>{register ? 'Get started with interview practice.' : 'Sign in to continue your interview practice.'}</p>
      {error && <ErrorBox message={error} />}
      {notice && <p role="status">{notice}</p>}
      {!notice && <form className="form-stack" onSubmit={submit}>
        {register && <label>Full name<input name="name" required maxLength={100} autoComplete="name" /></label>}
        <label>Email<input name="email" required type="email" autoComplete="email" /></label>
        <label>Password<input name="password" required type="password" minLength={register ? 12 : 8} maxLength={72}
          autoComplete={register ? 'new-password' : 'current-password'} /></label>
        <button className="button primary" disabled={pending}>{pending ? 'Please wait…' : register ? 'Create account' : 'Sign in'}</button>
      </form>}
      <p className="auth-switch">{register ? 'Already registered?' : 'New to InterviewAI?'} <Link state={state} to={register ? '/login' : '/register'}>{register ? 'Sign in' : 'Create an account'}</Link></p>
      <p className="auth-switch"><Link to="/demo">View a sample report</Link></p>
    </section>
  </main>
}
