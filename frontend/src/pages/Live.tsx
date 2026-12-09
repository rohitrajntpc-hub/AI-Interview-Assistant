import { useEffect, useRef, useState, type FormEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, Navigate, useParams } from 'react-router-dom'
import { ArrowRight, Check, Clock3, Keyboard, Mic, MicOff, Video, VideoOff, Volume2, VolumeX } from 'lucide-react'
import { DemoBadge, ErrorBox, Loading, PageHeading } from '../components/UI'
import { InterviewAvatar } from '../components/InterviewAvatar'
import { useAuth } from '../context/Auth'
import { useSpeechRecognition } from '../hooks/useSpeechRecognition'
import { api, errorText } from '../services/api'
import type { Interview } from '../services/interviews'

type Question = { id: string; position: number; category: string; prompt: string; is_follow_up: boolean }
export type Detail = Interview & {
  source: 'mock' | 'openai'; phase: string; current_question: Question | null
  started_at: string | null; ends_at: string | null; planned_questions: number; answered_questions: number
}
const names: Record<string, string> = { intro: 'Introduction', technical: 'Technical', dsa: 'Data structures and algorithms',
  project: 'Project experience', behavioral: 'Behavioral', situational: 'Situational', hr: 'HR' }

function Progress({ data }: { data: Detail }) {
  const steps = ['Setup', 'Introduction', 'Questions', 'Evaluation', 'Report']
  const active = data.status === 'ready' ? 0 : data.current_question?.category === 'intro' ? 1 : 2
  return <aside className="card flow-card"><h2>Interview Flow</h2>
    <ol>{steps.map((step, index) => <li key={step} className={index === active ? 'flow-current' : ''}
      aria-current={index === active ? 'step' : undefined}>
      <span className="flow-dot">{index < active ? <Check size={15} aria-hidden /> : index === active ? <b /> : null}</span>
      <strong>{step}</strong></li>)}</ol>
    {data.planned_questions > 0 && <div className="flow-count">
      <progress value={data.answered_questions} max={data.planned_questions}
        aria-label={data.answered_questions + ' of ' + data.planned_questions + ' questions answered'} />
      <p>{data.answered_questions} of {data.planned_questions} answered</p></div>}
  </aside>
}

function Camera() {
  const [on, setOn] = useState(false)
  const [waiting, setWaiting] = useState(false)
  const [error, setError] = useState('')
  const media = useRef<MediaStream>()
  const preview = useRef<HTMLVideoElement>(null)
  const generation = useRef(0)

  function stop() {
    generation.current++
    media.current?.getTracks().forEach(track => track.stop())
    media.current = undefined
  }

  useEffect(() => stop, [])
  useEffect(() => {
    if (on && preview.current) preview.current.srcObject = media.current ?? null
  }, [on])

  async function toggle() {
    if (on) { stop(); setOn(false); return }
    if (!navigator.mediaDevices?.getUserMedia) { setError('Camera preview requires a supported browser and a secure connection.'); return }
    setWaiting(true); setError('')
    const request = ++generation.current
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: true, audio: false })
      if (request !== generation.current) { stream.getTracks().forEach(track => track.stop()); return }
      media.current = stream
      setOn(true)
    } catch {
      if (request === generation.current) setError('Camera access was unavailable. Check browser permissions.')
    } finally {
      if (request === generation.current) setWaiting(false)
    }
  }
  return <div className="camera-panel">
    <button type="button" className="button secondary small" aria-pressed={on} disabled={waiting} onClick={toggle}>
      {on ? <VideoOff size={18} aria-hidden /> : <Video size={18} aria-hidden />}
      {waiting ? 'Opening camera…' : on ? 'Stop camera' : 'Camera preview'}</button>
    {on && <video ref={preview} autoPlay playsInline muted aria-label="Local camera preview" />}
    {error && <ErrorBox message={error} />}
  </div>
}

function Timer({ until, onExpiry }: { until: string | null; onExpiry: (expired: boolean) => void }) {
  const estimate = () => until ? Math.max(0, Math.ceil((Date.parse(until) - Date.now()) / 1000)) : 0
  const [seconds, setSeconds] = useState(estimate)
  useEffect(() => {
    if (!until) return
    const deadline = Date.parse(until)
    const tick = () => setSeconds(Math.max(0, Math.ceil((deadline - Date.now()) / 1000)))
    tick()
    const interval = window.setInterval(tick, 1000)
    return () => window.clearInterval(interval)
  }, [until])
  useEffect(() => { if (until) onExpiry(seconds === 0) }, [seconds, until, onExpiry])
  return <span className="timer" aria-label="Time remaining"><Clock3 size={16} aria-hidden />
    {Math.floor(seconds / 60).toString().padStart(2, '0')}:{(seconds % 60).toString().padStart(2, '0')}</span>
}

function QuestionCard({ question, answer, busy, expired, error }: {
  question: Question; answer: (data: Record<string, unknown>) => void; busy: boolean; expired: boolean; error?: string
}) {
  const { user } = useAuth()
  const [text, setText] = useState('')
  const [mode, setMode] = useState<'text' | 'voice'>('text')
  const [usedVoice, setUsedVoice] = useState(false)
  const speech = useSpeechRecognition(user?.language ?? 'en-US', words => {
    setText(value => (value.trimEnd() + ' ' + words).trimStart().slice(0, 3200))
    setUsedVoice(true)
  })

  function submit(skip = false) {
    if (!text.trim() || expired || busy || speech.listening) return
    answer({ question_id: question.id, text, mode: usedVoice ? 'voice' : 'text',
      pause_seconds: +speech.pauses.current.toFixed(2), skip_follow_up: skip })
  }

  function formSubmit(event: FormEvent<HTMLFormElement>) { event.preventDefault(); submit() }
  return <form className="form-stack question-form" onSubmit={formSubmit}>
    <div className="input-mode" role="group" aria-label="Answer input mode">
      <button type="button" className="button secondary small" aria-pressed={mode === 'text'}
        onClick={() => { speech.stop(); setMode('text') }}><Keyboard size={17} aria-hidden /> Text</button>
      <button type="button" className="button secondary small" aria-pressed={mode === 'voice'}
        onClick={() => setMode('voice')}><Mic size={17} aria-hidden /> Voice</button>
    </div>
    {mode === 'voice' && (speech.supported ?
      <button type="button" className="button secondary" disabled={expired || busy} aria-pressed={speech.listening}
        onClick={speech.listening ? speech.stop : speech.start}>
        {speech.listening ? <MicOff size={19} aria-hidden /> : <Mic size={19} aria-hidden />}
        {speech.listening ? 'Stop microphone' : 'Start microphone'}
      </button> : <p role="status">Speech recognition is unavailable in this browser. You can type below.</p>)}
    {speech.error && <ErrorBox message={speech.error} />}
    {speech.interim && <p className="muted" aria-live="off">{speech.interim}</p>}
    <label>Your answer<textarea value={text} onChange={event => setText(event.target.value)} rows={5} maxLength={3200}
      disabled={expired || busy} placeholder="Write your answer or use the microphone." required /></label>
    {error && <ErrorBox message={error} />}
    <div className="button-row">
      <button className="button primary" disabled={!text.trim() || busy || expired || speech.listening}>
        {busy ? 'Saving answer…' : error ? 'Retry answer' : 'Send answer'} <ArrowRight size={17} aria-hidden />
      </button>
      {error && <button className="button secondary" type="button" disabled={expired || busy || speech.listening}
        onClick={() => submit(true)}>Continue without a follow-up</button>}
    </div>
  </form>
}

function Active({ detail, update }: { detail: Detail; update: (row: Detail) => void }) {
  const { user } = useAuth()
  const question = detail.current_question
  const [expired, setExpired] = useState(false)
  const [speaking, setSpeaking] = useState(false)
  const [muted, setMuted] = useState(false)
  const [autoVoice, setAutoVoice] = useState(false)
  const [confirm, setConfirm] = useState(false)
  const [speechError, setSpeechError] = useState('')
  const synth = window.speechSynthesis
  const answer = useMutation({
    mutationFn: async (payload: Record<string, unknown>) => (await api.post<Detail>('/interviews/' + detail.id + '/answer', payload)).data,
    onSuccess: update,
  })
  const complete = useMutation({
    mutationFn: async () => (await api.post<Detail>('/interviews/' + detail.id + '/complete')).data,
    onSuccess: update,
  })

  useEffect(() => {
    setSpeaking(false)
    if (!question || !synth || muted || !autoVoice) return
    const voice = new SpeechSynthesisUtterance(question.prompt)
    voice.lang = user?.language ?? 'en-US'
    const preferred = synth.getVoices().find(value => value.voiceURI === user?.voice)
    if (preferred) voice.voice = preferred
    voice.onstart = () => { setSpeaking(true); setSpeechError('') }
    voice.onend = () => setSpeaking(false)
    voice.onerror = event => {
      setSpeaking(false)
      if (event.error !== 'canceled' && event.error !== 'interrupted') setSpeechError('Voice playback is unavailable. Read the question below.')
    }
    synth.speak(voice)
    return () => { voice.onstart = null; voice.onend = null; voice.onerror = null; synth.cancel() }
  }, [question?.id, question?.prompt, synth, muted, autoVoice, user?.language, user?.voice])

  if (!question) return <ErrorBox message="The question could not be loaded. Reload the interview to continue." retry={() => window.location.reload()} />

  return <div className="live-grid">
    <section className="card live-card">
      <div className="section-head"><h2>AI interviewer</h2><Timer until={detail.ends_at} onExpiry={setExpired} /></div>
      <InterviewAvatar speaking={speaking} />
      <div className="live-controls">
        {synth && <button type="button" className="button secondary small" aria-pressed={autoVoice && !muted}
          onClick={() => { setMuted(false); setAutoVoice(value => muted ? true : !value) }}>
          <Volume2 size={17} aria-hidden /> {autoVoice && !muted ? 'Voice on' : 'Read questions aloud'}</button>}
        {synth && <button type="button" className="button secondary small" aria-pressed={muted}
          onClick={() => setMuted(!muted)}>{muted ? <Volume2 size={17} aria-hidden /> : <VolumeX size={17} aria-hidden />}
          {muted ? 'Unmute' : 'Mute'}</button>}
        <Camera />
      </div>
      {speechError && <ErrorBox message={speechError} />}
      <div className="current-question" aria-live="polite">
        <p>{question.is_follow_up ? 'Follow-up' : names[question.category]} · Question {question.position}</p>
        <h3>{question.prompt}</h3>
      </div>
      {expired && <p className="notice" role="status">Time is up. End the interview to keep the answers you submitted.</p>}
      <QuestionCard key={question.id} question={question} answer={answer.mutate} busy={answer.isPending || complete.isPending}
        expired={expired} error={answer.isError ? errorText(answer.error) : undefined} />
      {complete.isError && <ErrorBox message={errorText(complete.error)} retry={() => complete.mutate()} />}
      <div className="live-end">
        {confirm ? <div className="button-row"><p>End this interview and keep your submitted answers?</p>
          <button type="button" className="button secondary" disabled={complete.isPending} onClick={() => setConfirm(false)}>Continue interview</button>
          <button type="button" className="button danger" disabled={complete.isPending || answer.isPending} onClick={() => complete.mutate()}>
            {complete.isPending ? 'Ending…' : 'End and view report'}</button></div> :
          <button type="button" className="button secondary" disabled={answer.isPending} onClick={() => setConfirm(true)}>End interview</button>}
      </div>
    </section>
    <Progress data={detail} />
  </div>
}

export function Live() {
  const id = useParams().id
  const cache = useQueryClient()
  const query = useQuery({ queryKey: ['live', id], queryFn: async () => (await api.get<Detail>('/interviews/' + id)).data })
  function update(data: Detail) {
    cache.setQueryData(['live', id], data)
    cache.setQueryData(['interview', id], data)
    void cache.invalidateQueries({ queryKey: ['dashboard'] })
    void cache.invalidateQueries({ queryKey: ['history'] })
    if (data.status === 'completed') void cache.invalidateQueries({ queryKey: ['report', id] })
  }
  const start = useMutation({
    mutationFn: async () => (await api.post<Detail>('/interviews/' + id + '/start')).data, onSuccess: update,
  })
  if (query.isPending) return <Loading text="Loading interview…" />
  if (query.isError) return <ErrorBox message={errorText(query.error)} retry={() => query.refetch()} />
  const detail = query.data
  if (detail.status === 'completed') return <Navigate to={'/reports/' + detail.id} replace />
  return <>
    <PageHeading title="Live Interview" description={detail.role + ' · ' + detail.level + ' · ' + detail.difficulty}
      action={detail.source === 'mock' ? <DemoBadge /> : undefined} />
    {detail.status === 'ready' ? <div className="live-grid">
      <section className="card live-card"><h2>Ready to begin?</h2>
        <InterviewAvatar speaking={false} />
        <p className="mb-4">Your {detail.duration}-minute timer starts when the first question is ready.</p>
        {start.isError && <ErrorBox message={errorText(start.error)} retry={() => start.mutate()} />}
        <div className="button-row"><button className="button primary" disabled={start.isPending} onClick={() => start.mutate()}>
          {start.isPending ? 'Preparing questions…' : 'Begin interview'} <ArrowRight size={17} aria-hidden /></button>
          <Link className="button secondary" to="/interviews">Return to interviews</Link></div>
      </section><Progress data={detail} />
    </div> : <Active detail={detail} update={update} />}
  </>
}
