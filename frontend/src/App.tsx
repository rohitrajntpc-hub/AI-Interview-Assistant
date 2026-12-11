import { lazy, Suspense } from 'react'
import { createBrowserRouter, createRoutesFromElements, Navigate, Outlet, Route, useLocation } from 'react-router-dom'
import { ErrorBox, Loading } from './components/UI'
import { useAuth } from './context/Auth'
import { Workspace } from './layouts/Workspace'
import { returnPath, SignIn } from './pages/SignIn'

const Dashboard = lazy(() => import('./pages/Dashboard').then(module => ({ default: module.Dashboard })))
const History = lazy(() => import('./pages/History').then(module => ({ default: module.History })))
const Account = lazy(() => import('./pages/Account').then(module => ({ default: module.Account })))
const Setup = lazy(() => import('./pages/Setup').then(module => ({ default: module.Setup })))
const Live = lazy(() => import('./pages/Live').then(module => ({ default: module.Live })))
const Report = lazy(() => import('./pages/Report').then(module => ({ default: module.Report })))

function Gate({ privateRoute }: { privateRoute: boolean }) {
  const { user, loading, connectionError, retry } = useAuth()
  const { pathname, search, hash, state } = useLocation()
  if (loading) return <Loading text="Checking your session…" />
  if (connectionError) return <div className="auth-page"><ErrorBox message="Could not check your session." retry={retry} /></div>
  if (privateRoute && !user) return <Navigate to="/login" replace state={{ returnTo: pathname + search + hash }} />
  if (!privateRoute && user) return <Navigate to={returnPath(state)} replace />
  return <Outlet />
}

function ProtectedLayout() {
  return <Suspense fallback={<Loading text="Loading page…" />}><Workspace /></Suspense>
}

export const router = createBrowserRouter(createRoutesFromElements(
  <Route errorElement={<ErrorBox message="Could not load this page." retry={() => window.location.reload()} />}>
    <Route element={<Gate privateRoute={false} />}>
      <Route path="/login" element={<SignIn key="login" mode="login" />} />
      <Route path="/register" element={<SignIn key="register" mode="register" />} />
    </Route>
    <Route element={<Gate privateRoute />}>
      <Route element={<ProtectedLayout />}>
        <Route path="/dashboard" element={<Dashboard />} />
        <Route path="/interviews/new" element={<Setup />} />
        <Route path="/interview/:id" element={<Live />} />
        <Route path="/interviews" element={<History />} />
        <Route path="/reports/:id" element={<Report />} />
        <Route path="/reports" element={<History key="reports" reports />} />
        <Route path="/profile" element={<Account key="profile" />} />
        <Route path="/settings" element={<Account key="settings" settings />} />
      </Route>
    </Route>
    <Route path="*" element={<Navigate to="/dashboard" replace />} />
  </Route>,
))
