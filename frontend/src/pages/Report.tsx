import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Check, ChevronDown, Download, Lightbulb, RotateCcw, Target, TrendingUp } from 'lucide-react'
import type { ReactNode } from 'react'
import { Link, useParams } from 'react-router-dom'
import { DemoBadge, ErrorBox, Loading } from '../components/UI'
import { api, errorText } from '../services/api'
import { formatDate, type EvaluationSource, type Interview } from '../services/interviews'

type Metric = 'technical' | 'communication' | 'problem_solving' | 'confidence'
type PreviousAttempt = { id: string; completed_at: string; overall: number; metrics: Record<Metric, number | null> }
type Assessment = {
  scores: Record<string, number>; correct_answer_summary: string; missing_concepts: string[]
  strengths: string[]; weaknesses: string[]; suggestions: string[]
}
type Evaluation = { source: EvaluationSource; rubric: string; overall: number; confidence: number; assessment: Assessment }
export type ReportData = Interview & {
  source: EvaluationSource; answered_questions: number; closing_message: string
  previous_attempt?: PreviousAttempt | null
  summary: { metrics: Record<Metric, number | null>; strengths: string[]; weaknesses: string[]; learning_topics: string[]; next_steps: string[] }
  questions: { position: number; category: string; prompt: string; answer: string | null; evaluation: Evaluation | null }[]
}
const rings: { key: Metric; name: string; color: string }[] = [
  { key: 'technical', name: 'Technical', color: '#247e58' },
  { key: 'communication', name: 'Communication', color: '#3867d6' },
  { key: 'problem_solving', name: 'Problem Solving', color: '#ad5e24' },
  { key: 'confidence', name: 'Confidence', color: '#754ad4' },
]

function FeedbackList({ items, empty }: { items: string[]; empty: string }) {
  return items.length ? <ul className="feedback-list">{items.map(item => <li key={item}>{item}</li>)}</ul> : <p>{empty}</p>
}

const pointFormat = new Intl.NumberFormat('en', { maximumFractionDigits: 1, minimumFractionDigits: 1, signDisplay: 'exceptZero' })

function AttemptComparison({ report, previous }: { report: ReportData; previous: PreviousAttempt }) {
  const rows = [
    { name: 'Overall', current: report.overall, prior: previous.overall },
    ...rings.filter(ring => ring.key !== 'confidence').map(ring => ({
      name: ring.name, current: report.summary.metrics[ring.key], prior: previous.metrics[ring.key],
    })),
  ]

  return <section className="card attempt-comparison" aria-labelledby="attempt-comparison-heading">
    <div className="section-head"><h2 id="attempt-comparison-heading">Compare with last attempt</h2></div>
    <p>
      Same role, level, difficulty, duration, and evaluation mode.{' '}
      <Link to={'/reports/' + previous.id}>View the report from {formatDate(previous.completed_at)}</Link>.
    </p>
    <table>
      <thead><tr><th scope="col">Score</th><th scope="col">Previous</th><th scope="col">Current</th><th scope="col">Change</th></tr></thead>
      <tbody>{rows.map(({ name, prior, current }) => {
        if (prior === null || current === null) return null
        const change = Number(current.toFixed(1)) - Number(prior.toFixed(1))
        return <tr key={name}><th scope="row">{name}</th><td>{prior.toFixed(1)}</td><td>{current.toFixed(1)}</td>
          <td>{pointFormat.format(change)}</td></tr>
      })}</tbody>
    </table>
  </section>
}

function QuestionDetails({ question }: { question: ReportData['questions'][number] }) {
  const item = question.evaluation
  return <details className="question-detail">
    <summary><div><span>Question {question.position} · {question.category === 'dsa' ? 'DSA' : question.category}</span>
      <strong>{question.prompt}</strong></div>
      <span className="question-score">{item ? item.overall.toFixed(1) + '/10' : 'Unscored'}</span><ChevronDown size={18} aria-hidden /></summary>
    <div className="question-detail-content">
      <h3>Your answer</h3><p className="candidate-answer">{question.answer ?? 'No answer submitted.'}</p>
      {item && <>
        <h3 className="capitalize">{item.rubric} rubric</h3>
        <dl className="rubric-grid">
          {Object.entries(item.assessment.scores).map(([criterion, score]) => <div key={criterion}>
            <dt>{criterion.replaceAll('_', ' ')}</dt><dd>{score.toFixed(1)}/10</dd></div>)}
          <div><dt>Confidence (estimated)</dt><dd>{item.confidence.toFixed(1)}/10</dd></div>
        </dl>
        <h3>Suggested answer</h3><p>{item.assessment.correct_answer_summary}</p>
        <div className="question-feedback-grid">
          <section><h3>Strengths</h3><FeedbackList items={item.assessment.strengths} empty="No strengths listed." /></section>
          <section><h3>Areas to improve</h3><FeedbackList items={item.assessment.weaknesses} empty="No weaknesses listed." /></section>
          <section><h3>Missing concepts</h3><FeedbackList items={item.assessment.missing_concepts} empty="No missing concepts listed." /></section>
          <section><h3>Suggestions</h3><FeedbackList items={item.assessment.suggestions} empty="No suggestions listed." /></section>
        </div>
      </>}
    </div>
  </details>
}

export function Report() {
  const { id } = useParams()
  const cache = useQueryClient()
  const query = useQuery({ queryKey: ['report', id], queryFn: async () => (await api.get<ReportData>('/reports/' + id)).data })
  const regenerate = useMutation({
    mutationFn: async () => (await api.post<ReportData>('/ai/generate-feedback', { interview_id: id })).data,
    onSuccess: data => {
      cache.setQueryData(['report', id], data)
      void cache.invalidateQueries({ queryKey: ['dashboard'] })
      void cache.invalidateQueries({ queryKey: ['history'] })
    },
  })
  const download = useMutation({
    mutationFn: async () => {
      const result = await api.get<Blob>('/reports/' + id + '/pdf', { responseType: 'blob' })
      const href = URL.createObjectURL(result.data)
      const link = document.createElement('a')
      link.href = href
      link.download = 'interview-feedback-' + id + '.pdf'
      document.body.append(link)
      link.click()
      link.remove()
      window.setTimeout(() => URL.revokeObjectURL(href), 1000)
    },
  })
  if (query.isPending) return <Loading text="Loading your feedback…" />
  if (!query.data) return <>
    <ErrorBox message={errorText(query.error)} retry={() => query.refetch()} />
    {regenerate.isError && <ErrorBox message={errorText(regenerate.error)} />}
    <div className="button-row">
      <Link className="button secondary" to="/reports">Back to reports</Link>
      <button className="button primary" disabled={regenerate.isPending} onClick={() => regenerate.mutate()}>
        {regenerate.isPending ? 'Generating…' : 'Generate feedback'}</button>
    </div>
  </>
  return <>
    {download.isError && <ErrorBox message={errorText(download.error)} retry={() => download.mutate()} />}
    <ReportContent report={query.data} downloadAction={
      <button className="button secondary" disabled={download.isPending} onClick={() => download.mutate()}>
        <Download size={18} aria-hidden /> {download.isPending ? 'Preparing PDF…' : 'Download PDF'}</button>
    } nextAction={
      <Link className="button primary mt-4" to={'/interviews/new?retry=' + id}><RotateCcw size={17} aria-hidden /> Try Again</Link>
    } />
  </>
}

export function ReportContent({ report, downloadAction, nextAction, title = 'Interview Completed!' }: {
  report: ReportData; downloadAction?: ReactNode; nextAction?: ReactNode; title?: string
}) {
  const summary = report.summary
  return <div className="report-page">
    <section className="dashboard-hero completion-banner">
      <div><span className="completion-mark"><Check size={24} aria-hidden /></span>
        <h1>{title}</h1><p>{report.role} · {report.level} · {report.difficulty}{report.completed_at ? ' · ' + formatDate(report.completed_at) : ''}</p>
        <p>{report.closing_message}</p>
        {report.source === 'mock' && <DemoBadge />}
      </div>
      <div className="completion-score">
        <div className="completion-ring" style={{ backgroundImage: 'conic-gradient(#fff ' + ((report.overall ?? 0) * 10) + '%, #ffffff45 0)' }}>
          <div><strong>{report.overall === null ? '—' : report.overall.toFixed(1)}</strong>
            <span>{report.overall === null ? 'Unscored' : 'out of 10'}</span></div>
        </div>
        <span>Overall score</span>
      </div>
    </section>
    <section className="card">
      <div className="section-head report-section-head"><h2>Performance Overview</h2>{downloadAction}</div>
      {report.answered_questions === 0 && <p className="muted">No answers were submitted for scoring.</p>}
      <div className="score-rings">
        {rings.map(ring => {
          const score = summary.metrics[ring.key]
          return <div className="ring-cell" key={ring.key}>
            <div className="score-ring" aria-hidden="true" style={{ background: 'conic-gradient(' + ring.color + ' ' + ((score ?? 0) * 10) + '%, var(--line) 0)' }}>
              <span>{score === null ? '—' : score.toFixed(1)}</span></div>
            <strong>{ring.name}{ring.key === 'confidence' && <small>Estimated</small>}</strong>
            <span className="sr-only">{score === null ? 'Unscored' : score.toFixed(1) + ' out of 10'}</span>
          </div>
        })}
      </div>
    </section>
    {report.previous_attempt && <AttemptComparison report={report} previous={report.previous_attempt} />}
    <div className="feedback-grid">
      <section className="card"><div className="section-head"><h2><TrendingUp size={21} aria-hidden /> Strengths</h2></div>
        <FeedbackList items={summary.strengths} empty="No strengths were recorded." /></section>
      <section className="card"><div className="section-head"><h2><Target size={21} aria-hidden /> Areas to Improve</h2></div>
        <FeedbackList items={summary.weaknesses} empty="No areas for improvement were recorded." /></section>
    </div>
    <section className="card"><div className="section-head"><h2>Detailed Feedback</h2></div>
      {report.questions.length ? report.questions.map(question => <QuestionDetails key={question.position} question={question} />) : <p>No questions were recorded.</p>}
    </section>
    <section className="card">
      <div className="section-head"><h2><Lightbulb size={21} aria-hidden /> Next Steps</h2></div>
      <div className="feedback-grid">
        <div><h3>Learning topics</h3><FeedbackList items={summary.learning_topics} empty="No learning topics were recorded." /></div>
        <div><h3>Practice suggestions</h3><FeedbackList items={summary.next_steps} empty="Complete another session to get practice suggestions." /></div>
      </div>
      {nextAction}
    </section>
  </div>
}
