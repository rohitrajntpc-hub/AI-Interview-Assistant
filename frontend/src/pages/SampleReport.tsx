import { Link } from 'react-router-dom'
import { Brand } from '../components/UI'
import report from '../demo/sample-report.json'
import { ReportContent, type ReportData } from './Report'

const sample = report as ReportData

export function SampleReport() {
  return <main className="sample-page">
    <header>
      <Link to="/demo" aria-label="InterviewAI sample report"><Brand /></Link>
      <Link className="button secondary" to="/login">Sign in</Link>
    </header>
    <p className="sample-intro">Explore feedback from a fictional Python interview. No account required.</p>
    <ReportContent report={sample} title="Sample Interview Report" nextAction={
      <Link className="button primary mt-4" to="/interviews/new">Start your own interview</Link>
    } />
  </main>
}
