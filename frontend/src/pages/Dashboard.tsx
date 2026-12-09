import { useQuery } from '@tanstack/react-query'
import { Activity, ArrowRight, BarChart3, CalendarCheck, ClipboardList, Sparkles } from 'lucide-react'
import { Link } from 'react-router-dom'
import { lazy, Suspense } from 'react'
import { ErrorBox, Loading, PageHeading } from '../components/UI'
import { InterviewList } from '../components/InterviewList'
import { useAuth } from '../context/Auth'
import { api, errorText } from '../services/api'
import type { DashboardData } from '../services/interviews'

const TrendChart = lazy(() => import('../components/TrendChart'))

export function Dashboard() {
  const { user } = useAuth()
  const query = useQuery({ queryKey: ['dashboard'], queryFn: async () => (await api.get<DashboardData>('/dashboard')).data })
  const data = query.data
  const metrics = data && [
    ['Total interviews', data.total, ClipboardList, 'purple'],
    ['Completed', data.completed, CalendarCheck, 'green'],
    ['In progress', data.active, Activity, 'blue'],
    ['Average score', data.average_score === null ? '—' : data.average_score.toFixed(1) + '/10', BarChart3, 'orange'],
  ] as const

  return <>
    <PageHeading title={user ? 'Welcome back, ' + user.name.split(/\s+/)[0] : 'Dashboard'} description="Track your practice and build your interview skills." />
    <section className="dashboard-hero">
      <div><h2>Ready to practice?</h2><p>Choose a role and work through a tailored interview.</p>
        <Link className="button hero-button" to="/interviews/new">Start an interview <ArrowRight size={18} aria-hidden /></Link>
      </div>
      <div className="hero-art" aria-hidden><span /><Sparkles size={76} strokeWidth={1.2} /></div>
    </section>
    {query.isPending && <Loading text="Loading your dashboard…" />}
    {query.isError && <ErrorBox message={errorText(query.error)} retry={() => query.refetch()} />}
    {data && metrics && <>
      <dl className="stat-grid">{metrics.map(([label, value, Icon, color]) =>
        <div className="card stat" key={label}><dt><span className={'tile-icon tile-' + color}><Icon size={20} aria-hidden /></span>{label}</dt><dd>{value}</dd></div>)}</dl>
      <div className="dashboard-columns">
        <section className="card"><div className="section-head"><h2>Recent interviews</h2><Link to="/interviews">View all <ArrowRight size={15} aria-hidden /></Link></div>
          {data.recent.length ? <InterviewList interviews={data.recent} compact /> : <div className="empty-inline"><ClipboardList size={30} aria-hidden /><p>Your practice sessions will appear here.</p></div>}</section>
        <section className="card"><div className="section-head"><h2>Score trend</h2></div>
          {data.trend.length ? <Suspense fallback={<Loading text="Loading score chart…" />}><TrendChart interviews={data.trend} /></Suspense> : <div className="empty-inline"><BarChart3 size={30} aria-hidden /><p>Complete an interview to see your score.</p></div>}
        </section>
      </div>
    </>}
  </>
}
