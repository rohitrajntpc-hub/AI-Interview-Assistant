import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { Plus } from 'lucide-react'
import { Empty, ErrorBox, Loading, PageHeading } from '../components/UI'
import { InterviewList } from '../components/InterviewList'
import { api, errorText } from '../services/api'
import { roles, type Interview } from '../services/interviews'

const pageSize = 20
export function History({ reports = false }: { reports?: boolean }) {
  const [search, setSearch] = useState('')
  const [role, setRole] = useState('')
  const [status, setStatus] = useState('')
  const [sort, setSort] = useState('newest')
  const [page, setPage] = useState(0)
  const params = { search: search || undefined, role: role || undefined, status: reports ? 'completed' : status || undefined,
    sort, offset: page * pageSize, limit: pageSize + 1 }
  const query = useQuery({
    queryKey: ['history', reports, params], queryFn: async ({ signal }) => (await api.get<Interview[]>(reports ? '/reports' : '/interviews', { params, signal })).data,
  })
  const results = query.data?.slice(0, pageSize)
  return <>
    <PageHeading title={reports ? 'Feedback Reports' : 'My Interviews'}
      description={reports ? 'Review feedback from your completed sessions.' : 'Find, resume, and revisit your practice sessions.'}
      action={<Link className="button primary" to="/interviews/new"><Plus size={18} aria-hidden /> Start interview</Link>} />
    <div className={'card filters' + (reports ? ' report-filters' : '')}>
      <label>Search<input type="search" maxLength={80} placeholder="Role, level, or difficulty" value={search}
        onChange={event => { setSearch(event.target.value); setPage(0) }} /></label>
      <label>Role<select value={role} onChange={event => { setRole(event.target.value); setPage(0) }}>
        <option value="">All roles</option>{roles.map(item => <option key={item}>{item}</option>)}</select></label>
      {!reports && <label>Status<select value={status} onChange={event => { setStatus(event.target.value); setPage(0) }}>
        <option value="">All statuses</option><option value="ready">Ready</option><option value="active">In progress</option>
        <option value="completed">Completed</option></select></label>}
      <label>Sort<select value={sort} onChange={event => { setSort(event.target.value); setPage(0) }}>
        <option value="newest">Newest first</option><option value="oldest">Oldest first</option><option value="score">Highest score</option></select></label>
    </div>
    {query.isPending && <Loading />}
    {query.isError && <ErrorBox message={errorText(query.error)} retry={() => query.refetch()} />}
    {results && (results.length ? <div className="card"><InterviewList interviews={results} /></div> :
      <Empty title={reports ? 'No reports found' : 'No interviews found'} detail={search || role || status || page ? 'Try a different filter.' : 'Start an interview to build your practice history.'}
        action="Start an interview" to="/interviews/new" />)}
    {(page > 0 || (query.data?.length ?? 0) > pageSize) && <div className="pagination">
      <button className="button secondary" disabled={page === 0} onClick={() => setPage(page - 1)}>Previous</button>
      <span>Page {page + 1}</span>
      <button className="button secondary" disabled={(query.data?.length ?? 0) <= pageSize} onClick={() => setPage(page + 1)}>Next</button>
    </div>}
  </>
}
