import { Navigate, Outlet, Route, Routes } from 'react-router-dom'
import { ErrorBox, Loading } from './components/UI'
import { useAuth } from './context/Auth'
import { Workspace } from './layouts/Workspace'
import { SignIn } from './pages/SignIn'
import { Dashboard } from './pages/Dashboard'
import { History } from './pages/History'
import { Account } from './pages/Account'
import { Setup } from './pages/Setup'
import { Live } from './pages/Live'
import { Report } from './pages/Report'

function Gate({ privateRoute }: { privateRoute: boolean }) {
  const { user, loading, connectionError, retry } = useAuth()
  if (loading) return <Loading text="Checking your session…" />
  if (connectionError) return <div className="auth-page"><ErrorBox message="Could not check your session." retry={retry} /></div>
  if (privateRoute && !user) return <Navigate to="/login" replace />
  if (!privateRoute && user) return <Navigate to="/dashboard" replace />
  return <Outlet />
}

export function App() {
  return <Routes>
    <Route element={<Gate privateRoute={false} />}>
      <Route path="/login" element={<SignIn key="login" mode="login" />} />
      <Route path="/register" element={<SignIn key="register" mode="register" />} />
    </Route>
    <Route element={<Gate privateRoute />}>
      <Route element={<Workspace />}>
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
  </Routes>
}
