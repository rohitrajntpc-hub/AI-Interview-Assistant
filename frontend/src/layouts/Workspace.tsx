import { useEffect, useRef, useState } from 'react'
import { ArrowUpRight, Bell, ChartNoAxesCombined, ClipboardList, LayoutDashboard, LogOut, Menu, PlusCircle, Settings, UserRound, X } from 'lucide-react'
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { Brand, DemoBadge, ErrorBox, Loading } from '../components/UI'
import { useAuth } from '../context/Auth'
import { api, errorText, signOut } from '../services/api'
import type { DashboardData } from '../services/interviews'

const routes = [
  ['/dashboard', 'Dashboard', LayoutDashboard],
  ['/interviews/new', 'Start Interview', PlusCircle],
  ['/interviews', 'My Interviews', ClipboardList],
  ['/reports', 'Feedback Reports', ChartNoAxesCombined],
  ['/profile', 'Profile', UserRound],
  ['/settings', 'Settings', Settings],
] as const

export function Workspace() {
  const { user, setUser } = useAuth()
  const [menuPath, setMenuPath] = useState<string | null>(null)
  const [notifications, setNotifications] = useState(false)
  const [message, setMessage] = useState('')
  const location = useLocation()
  const menu = menuPath === location.pathname
  const isDashboard = location.pathname === '/dashboard'
  const menuButton = useRef<HTMLButtonElement>(null)
  const showGlobalDemo = !/^\/(interview|reports)\/[^/]+/.test(location.pathname)
  const health = useQuery({ queryKey: ['health'], queryFn: () => api.get<{ source: string }>('/health').then(r => r.data), staleTime: 60000 })
  const dashboard = useQuery({
    queryKey: ['dashboard'], queryFn: async () => (await api.get<DashboardData>('/dashboard')).data,
    staleTime: 15000, enabled: isDashboard || notifications,
  })
  const latest = dashboard.data?.recent.find(interview => interview.status !== 'ready')

  useEffect(() => {
    if (!menu && !notifications) return
    function close(event: KeyboardEvent) {
      if (event.key !== 'Escape') return
      if (menu) { setMenuPath(null); menuButton.current?.focus() }
      setNotifications(false)
    }
    document.addEventListener('keydown', close)
    return () => document.removeEventListener('keydown', close)
  }, [menu, notifications])

  async function logout() {
    try { await signOut(); setUser(null) } catch (err) { setMessage(errorText(err)) }
  }

  return <div className="workspace">
    <a href="#main" className="skip-link">Skip to content</a>
    {menu && <button type="button" aria-label="Close navigation" className="mobile-overlay" onClick={() => setMenuPath(null)} />}
    <aside className={'sidebar' + (menu ? ' sidebar-open' : '')}>
      <Link to="/dashboard" className="sidebar-brand"><Brand />
        <span>Practice • Improve • Get Hired</span></Link>
      <nav aria-label="Main navigation">{routes.map(([path, name, Icon]) =>
        <NavLink key={path} to={path} end={path === '/interviews'}
          className={({ isActive }) => isActive || (path === '/interviews/new' && location.pathname.startsWith('/interview/')) ? 'active' : undefined}
          onClick={() => setMenuPath(null)}><Icon size={19} aria-hidden />{name}</NavLink>)}</nav>
      <div className="sidebar-bottom">
        <div className="promo"><h2>Ace Your Next Interview</h2><p>Build confidence one practice session at a time.</p>
          <Link to="/interviews/new">Start Now <ArrowUpRight size={16} aria-hidden /></Link></div>
        <button className="sign-out" onClick={logout}><LogOut size={17} aria-hidden /> Sign out</button>
      </div>
    </aside>
    <div className="workspace-main">
      <header className={isDashboard ? "topbar dashboard-topbar" : "topbar"}>
        <button ref={menuButton} className="icon-button mobile-menu" aria-label={menu ? 'Close navigation' : 'Open navigation'} aria-expanded={menu}
          onClick={() => setMenuPath(menu ? null : location.pathname)}>{menu ? <X size={22} /> : <Menu size={22} />}</button>
        {isDashboard && <div className="dashboard-greeting">
          <h1>{user ? 'Welcome back, ' + user.name.trim().split(/\s+/)[0] : 'Dashboard'}</h1>
          <p>Track your practice and build your interview skills.</p>
        </div>}
        <div className="topbar-status">{health.isPending && <span className="muted">Checking evaluation mode…</span>}
          {showGlobalDemo && health.data?.source === 'mock' && <DemoBadge />}
          {health.isError && <button className="button secondary small" onClick={() => health.refetch()}>Retry connection</button>}</div>
        <div className="account-tools">
          <div className="notification-wrap"><button className="icon-button" aria-label={latest ? "Notifications, interview activity available" : "Notifications"} aria-expanded={notifications}
            onClick={() => setNotifications(!notifications)}><Bell size={21} aria-hidden />
              {latest && <span className="notification-badge" aria-hidden />}</button>
            {notifications && <div className="notification-panel card"><strong>Notifications</strong>
              {dashboard.isPending ? <p role="status">Loading…</p> : dashboard.isError ? <p>Notifications are unavailable.</p> : latest ?
                <Link onClick={() => setNotifications(false)} to={(latest.status === 'completed' ? '/reports/' : '/interview/') + latest.id}>
                  {latest.status === 'completed' ? 'Feedback available' : 'Resume your interview'}</Link> : <p>You’re all caught up.</p>}
            </div>}
          </div>
          <Link to="/profile" className="user-avatar" aria-label="Your profile">{user?.name.trim().slice(0, 1).toUpperCase()}</Link>
        </div>
      </header>
      <main id="main" tabIndex={-1}>{message && <ErrorBox message={message} retry={logout} />}{health.isPending ? <Loading /> : <Outlet />}</main>
    </div>
  </div>
}
