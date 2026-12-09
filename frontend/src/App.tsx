import { Navigate, Outlet, Route, Routes } from 'react-router-dom'
import { ErrorBox, Loading, PageHeading } from './components/UI'
import { useAuth } from './context/Auth'
import { Workspace } from './layouts/Workspace'
import { SignIn } from './pages/SignIn'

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
        <Route path="/dashboard" element={<PageHeading title="Dashboard" />} />
        <Route path="/interviews/new" element={<PageHeading title="Start Interview" />} />
        <Route path="/interviews" element={<PageHeading title="My Interviews" />} />
        <Route path="/reports" element={<PageHeading title="Feedback Reports" />} />
        <Route path="/profile" element={<PageHeading title="Profile" />} />
        <Route path="/settings" element={<PageHeading title="Settings" />} />
      </Route>
    </Route>
    <Route path="*" element={<Navigate to="/dashboard" replace />} />
  </Routes>
}
