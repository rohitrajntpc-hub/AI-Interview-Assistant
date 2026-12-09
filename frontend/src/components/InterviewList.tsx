import { FileText, RotateCcw } from 'lucide-react'
import { Link } from 'react-router-dom'
import { formatDate, statuses, type Interview } from '../services/interviews'
import { DemoBadge } from './UI'

export function InterviewList({ interviews, compact = false }: { interviews: Interview[]; compact?: boolean }) {
  return <ul className="interview-list">
    {interviews.map(session => <li key={session.id}>
      <span className="tile-icon"><FileText size={20} aria-hidden /></span>
      <div className="interview-role"><strong>{session.role}</strong><p>{session.level} · {session.difficulty} · {session.duration} min</p>
        {session.status === "completed" && session.source === "mock" && <DemoBadge />}</div>
      <span className={'status-chip status-' + session.status}>{statuses[session.status]}</span>
      {!compact && <time className="interview-date" dateTime={session.created_at}>{formatDate(session.created_at)}</time>}
      {session.overall !== null && <span className="interview-score">{session.overall.toFixed(1)}/10</span>}
      <div className="interview-actions">
        <Link className="button secondary small" to={session.status === 'completed' ? '/reports/' + session.id : '/interview/' + session.id}>
          {session.status === 'completed' ? 'View report' : session.status === 'ready' ? 'Start' : 'Resume'}
        </Link>
        {!compact && session.status === 'completed' && <Link className="icon-button" aria-label={'Retry ' + session.role}
          to={'/interviews/new?retry=' + session.id}><RotateCcw size={17} aria-hidden /></Link>}
      </div>
    </li>)}
  </ul>
}
