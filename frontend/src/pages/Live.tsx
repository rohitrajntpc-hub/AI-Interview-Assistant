import { useCallback, useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, Navigate, useParams } from 'react-router-dom'
import { ArrowRight, Check, Clock3, Keyboard, Mic, MicOff, PhoneOff, Send, Video, VideoOff, Volume2, VolumeX } from 'lucide-react'
import { DemoBadge, ErrorBox, Loading, PageHeading } from '../components/UI'
import { InterviewAvatar } from '../components/InterviewAvatar'
import { DraftGuard } from '../components/DraftGuard'
import { ConversationTranscript, type ConversationTurn } from '../components/ConversationTranscript'
import { sendInterviewAnswer } from '../services/interviewerStream'
import { thinkingDelay } from '../services/turnTiming'
import { useAuth } from '../context/Auth'
import { useSpeechRecognition } from '../hooks/useSpeechRecognition'
import { useInterviewerVoice } from '../hooks/useInterviewerVoice'
import { defaultPersona, personas } from '../services/personas'
import { defaultVoice } from '../services/voice'
import { api, errorText, type Profile } from '../services/api'
import type { EvaluationSource, Interview } from '../services/interviews'

type Question = { id: string; position: number; category: string; prompt: string; is_follow_up: boolean }
export type Detail = Interview & {
  source: EvaluationSource; phase: string; current_question: Question | null
  conversation: ConversationTurn[]; paused_at: string | null
  started_at: string | null; ends_at: string | null; planned_questions: number; answered_questions: number
}
const names: Record<string, string> = { intro: 'Introduction', technical: 'Technical', dsa: 'Data structures and algorithms',
  project: 'Project experience', behavioral: 'Behavioral', situational: 'Situational', hr: 'HR' }

function Progress({ data }: { data: Detail }) {
  const steps = ['Setup', 'Introduction', 'Questions', 'Evaluation', 'Report']
  const active = data.status === 'ready' ? 0 : data.current_question?.category === 'intro' ? 1 : 2
  return <aside className="card flow-card"><h2>Interview Flow</h2>
    <ol>{steps.map((step, index) => <li key={step} className={index === active ? 'flow-current' : index < active ? 'flow-done' : ''}
      aria-current={index === active ? 'step' : undefined}>
      <span className="flow-dot">{index < active ? <Check size={15} aria-hidden /> : index === active ? <b /> : null}</span>
      <strong>{step}</strong></li>)}</ol>
    {data.planned_questions > 0 && <div className="flow-count">
      <progress value={data.answered_questions} max={data.planned_questions}
        aria-label={data.answered_questions + ' of ' + data.planned_questions + ' questions answered'} />
      <p>{data.answered_questions} of {data.planned_questions} answered</p></div>}
  </aside>
}

function Camera({ suspended }: { suspended: boolean }) {
  const [on, setOn] = useState(false)
  const [waiting, setWaiting] = useState(false)
  const [error, setError] = useState('')
  const media = useRef<MediaStream>()
  const preview = useRef<HTMLVideoElement>(null)
  const generation = useRef(0)

  const stop = useCallback(() => {
    generation.current++
    media.current?.getTracks().forEach(track => track.stop())
    media.current = undefined
  }, [])

  useEffect(() => {
    const hide = () => { stop(); setOn(false); setWaiting(false) }
    window.addEventListener('pagehide', hide)
    return () => { window.removeEventListener('pagehide', hide); stop() }
  }, [stop])
  useEffect(() => {
    if (suspended) { stop(); setOn(false); setWaiting(false) }
  }, [stop, suspended])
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
    } catch (err) {
      if (request === generation.current) {
        const messages: Record<string, string> = {
          NotAllowedError: 'Camera permission was denied. You can continue without the preview.',
          NotFoundError: 'No camera was found. You can continue without the preview.',
          NotReadableError: 'The camera is in use or unavailable. Close other apps and retry.',
        }
        setError(err instanceof DOMException ? messages[err.name] ?? 'Camera preview is unavailable.' : 'Camera preview is unavailable.')
      }
    } finally {
      if (request === generation.current) setWaiting(false)
    }
  }
  return <div className="camera-panel">
    <button type="button" className="button secondary small" aria-label={on ? "Turn Off camera" : "Turn On camera"} disabled={waiting || suspended} onClick={toggle}>
      {on ? <VideoOff size={18} aria-hidden /> : <Video size={18} aria-hidden />}
      {waiting ? 'Opening camera…' : on ? 'Turn Off' : 'Turn On Camera'}</button>
    {on && <video ref={preview} autoPlay playsInline muted aria-label="Local camera preview" />}
    {error && <ErrorBox message={error} />}
  </div>
}

function Timer({ until, paused, onExpiry }: { until: string | null; paused: string | null; onExpiry: (expired: boolean) => void }) {
  const estimate = () => until ? Math.max(0, Math.ceil((Date.parse(until) - (paused ? Date.parse(paused) : Date.now())) / 1000)) : 0
  const [seconds, setSeconds] = useState(estimate)
  useEffect(() => {
    if (!until) return
    const deadline = Date.parse(until)
    const tick = () => setSeconds(Math.max(0, Math.ceil((deadline - (paused ? Date.parse(paused) : Date.now())) / 1000)))
    tick()
    if (paused) return
    const interval = window.setInterval(tick, 1000)
    return () => window.clearInterval(interval)
  }, [paused, until])
  useEffect(() => { if (until) onExpiry(seconds === 0) }, [seconds, until, onExpiry])
  return <span className="timer" aria-label="Time remaining"><Clock3 size={16} aria-hidden />
    {Math.floor(seconds / 60).toString().padStart(2, '0')}:{(seconds % 60).toString().padStart(2, '0')}</span>
}

function QuestionCard({ question, replyPreview, answer, busy, expired, error, controls, textOnly, onTextOnly, onListening, onDraft, onRepeat, ending, muted, paused }: {
  question: Question; replyPreview: string; answer: (data: Record<string, unknown>) => void; busy: boolean; expired: boolean
  error?: string; controls: ReactNode; textOnly: boolean; onTextOnly: (value: boolean) => void
  onListening: (value: boolean) => void; onDraft: (value: boolean) => void; onRepeat: () => void; ending: boolean; muted: boolean; paused: boolean
}) {
  const { user } = useAuth()
  const [text, setText] = useState('')
  const [usedVoice, setUsedVoice] = useState(false)
  const response = useRef<HTMLTextAreaElement>(null)
  const request = useRef<{ text: string; id: string }>()
  const speech = useSpeechRecognition(user?.language ?? 'en-US', words => {
    setText(value => (value.trimEnd() + ' ' + words).trimStart().slice(0, 3200))
    setUsedVoice(true)
  }, () => onListening(true))

  useEffect(() => { onDraft(Boolean(text.trim())) }, [onDraft, text])
  useEffect(() => { onListening(speech.listening) }, [onListening, speech.listening])
  const cancelSpeech = speech.cancel
  useEffect(() => { if (expired || busy || ending || paused || muted) cancelSpeech() }, [busy, cancelSpeech, ending, expired, paused, muted])

  function toggleText() {
    if (!textOnly) {
      speech.cancel()
      response.current?.focus()
    }
    onTextOnly(!textOnly)
  }

  function submit(skip = false) {
    if (!text.trim() || expired || busy || paused || speech.listening) return
    if (request.current?.text !== text) request.current = { text, id: crypto.randomUUID() }
    answer({ question_id: question.id, turn_id: request.current.id, text, mode: usedVoice ? 'voice' : 'text',
      pause_seconds: +speech.pauses.current.toFixed(2), skip_follow_up: skip })
  }

  function formSubmit(event: FormEvent<HTMLFormElement>) { event.preventDefault(); submit() }
  return <>
    <div className="current-question">
      <p>{question.is_follow_up ? 'Follow-up' : names[question.category]} · Question {question.position}</p>
      <h3>{replyPreview || question.prompt}</h3>
    </div>
    <div className="live-controls" role="group" aria-label="Interview controls">
      {controls}
      {speech.supported && <button type="button" className="button secondary small" onClick={toggleText}>
        {textOnly ? <Mic size={17} aria-hidden /> : <Keyboard size={17} aria-hidden />}
        {textOnly ? 'Switch to Voice' : 'Switch to Text'}
      </button>}
    </div>
    <form className="form-stack question-form" onSubmit={formSubmit}>
      {speech.error && <ErrorBox message={speech.error} />}
      {speech.silence === 'patience' && <p className="voice-notice" role="status">Take your time, I’m here.</p>}
      {speech.silence === 'repeat' && <div className="button-row">
        <p role="status">Would it help to hear the question again?</p>
        <button type="button" className="button secondary small" onClick={() => { speech.cancel(); onRepeat() }}>Repeat the question</button>
      </div>}
      {!speech.supported && <p className="voice-notice">Speech recognition is unavailable in this browser. You can type your answer.</p>}
      {speech.interim && <p className="muted" aria-live="off">{speech.interim}</p>}
      <label>Your Response<textarea ref={response} value={text} onChange={event => setText(event.target.value)} rows={4} maxLength={3200}
        disabled={expired || busy || paused} placeholder={speech.supported && !textOnly ? 'Type your answer or use Speak.' : 'Type your answer here.'} required /></label>
      {error && <ErrorBox message={error} />}
      <div className="button-row response-actions">
        <button className="button primary" disabled={!text.trim() || busy || expired || paused || speech.listening}>
          <Send size={17} aria-hidden /> {busy ? 'Saving answer…' : error ? 'Retry answer' : 'Send Answer'}
        </button>
        {speech.supported && !textOnly && <button type="button" className="button secondary" disabled={expired || busy || paused}
          onClick={speech.listening ? speech.stop : speech.start}>
          {speech.listening ? <MicOff size={18} aria-hidden /> : <Mic size={18} aria-hidden />}
          {speech.listening ? 'Stop speaking' : 'Speak'}
        </button>}
        {error && <button className="button secondary" type="button" disabled={expired || busy || speech.listening}
          onClick={() => submit(true)}>Continue without a follow-up</button>}
      </div>
    </form>
  </>
}

function Active({ detail, update }: { detail: Detail; update: (row: Detail) => void }) {
  const { user, setUser } = useAuth()
  const settings = user ?? defaultVoice
  const question = detail.current_question
  const persona = personas[detail.interviewer_persona_id] ?? defaultPersona
  const voice = useInterviewerVoice()
  const [expired, setExpired] = useState(false)
  const [listening, setListening] = useState(false)
  const [textOnly, setTextOnly] = useState(false)
  const [confirm, setConfirm] = useState(false)
  const [dirty, setDirty] = useState(false)
  const [revealing, setRevealing] = useState(false)
  const [draftRevision, setDraftRevision] = useState(0)
  const reveal = useRef<number>()
  const answerRequest = useRef<AbortController>()
  const [streamText, setStreamText] = useState('')
  useEffect(() => () => {
    window.clearTimeout(reveal.current)
    answerRequest.current?.abort()
  }, [])
  const paused = detail.paused_at
  const answer = useMutation({
    mutationFn: ({ payload }: { payload: Record<string, unknown>; fromDraft?: boolean }) => {
      const controller = new AbortController()
      answerRequest.current = controller
      setStreamText('')
      return sendInterviewAnswer<Detail>('/interviews/' + detail.id + '/answer', payload, controller.signal, setStreamText)
    },
    onError: () => setStreamText(''),
    onSuccess: (row, { fromDraft }) => {
      window.clearTimeout(reveal.current)
      setRevealing(true)
      reveal.current = window.setTimeout(() => {
        setRevealing(false)
        setStreamText('')
        if (fromDraft) {
          setDirty(false)
          setDraftRevision(revision => revision + 1)
        }
        update(row)
      }, thinkingDelay())
    },
  })
  const complete = useMutation({
    mutationFn: async () => (await api.post<Detail>('/interviews/' + detail.id + '/complete')).data,
    onSuccess: row => { setDirty(false); update(row) },
  })

  const mute = useMutation({
    mutationFn: async (voice_muted: boolean) => (await api.patch<Profile>('/auth/me', { voice_muted })).data,
    onSuccess: setUser,
  })
  const muted = mute.isPending ? mute.variables ?? settings.voice_muted : settings.voice_muted
  const play = voice.play
  const stop = voice.stop
  const latest = detail.conversation.at(-1)
  const prompt = latest?.spoken_text ?? question?.prompt
  const { language, voice: voiceURI, voice_rate, voice_pitch } = settings
  const ending = complete.isPending
  const thinking = answer.isPending || revealing

  useEffect(() => {
    if (prompt && !muted && !textOnly && !expired && !ending && !thinking && (!paused || latest?.kind === 'pause')) {
      play(prompt, persona, { language, voice: voiceURI, voice_rate, voice_pitch, voice_muted: muted })
    }
    return stop
  }, [ending, expired, language, latest?.id, latest?.kind, muted, paused, persona, play, prompt, stop, textOnly, thinking, voice_pitch, voice_rate, voiceURI])

  function requestConversation(text: string) {
    if (!question || thinking || ending) return
    stop()
    answer.mutate({ payload: { question_id: question.id, turn_id: crypto.randomUUID(), text } })
  }

  function setAnswerMode(text: boolean) {
    if (text) stop()
    setTextOnly(text)
  }

  const updateListening = useCallback((value: boolean) => {
    if (value) stop()
    setListening(value)
  }, [stop])

  if (!question) return <ErrorBox message="The question could not be loaded. Reload the interview to continue." retry={() => window.location.reload()} />

  return <div className="live-grid">
    <DraftGuard dirty={dirty && !ending} />
    <section className="card live-card">
      <div className="section-head live-card-head">
        <div><h2>{persona.name} <span className="interviewer-label">AI Interviewer</span></h2><span className="interview-active-pill" data-paused={Boolean(paused)}>{paused ? 'Paused' : 'In Progress'}</span></div>
        <Timer until={detail.ends_at} paused={paused} onExpiry={setExpired} />
      </div>
      <div className="interviewer-panel">
        <InterviewAvatar persona={persona} speaking={voice.speaking} listening={listening} thinking={thinking}
          encouraged={latest?.kind === 'praise' || latest?.kind === 'encouragement' || latest?.kind === 'hint'} />
        {!muted && !textOnly && !listening && !expired && !thinking && <button type="button" className="avatar-audio"
          onClick={() => play(prompt ?? question.prompt, persona, settings)}>
          <Volume2 size={16} aria-hidden /> Read question aloud
        </button>}
        <span className="avatar-status" role="status">{thinking ? 'Thinking…' : listening ? 'Interviewer is listening' : voice.speaking ? 'Speaking' : ''}</span>
      </div>
      {voice.notice && <p className="voice-notice" role="status">{voice.notice}</p>}
      {mute.isError && <ErrorBox message={errorText(mute.error)} />}
      {expired && <p className="notice" role="status">Time is up. End the interview to keep the answers you submitted.</p>}
      <QuestionCard key={question.id + ':' + draftRevision} question={question} replyPreview={streamText} answer={payload => { stop(); answer.mutate({ payload, fromDraft: true }) }} busy={thinking || ending}
        onRepeat={() => requestConversation('repeat that')} muted={muted} paused={Boolean(paused)}
        expired={expired} ending={ending} textOnly={textOnly} onTextOnly={setAnswerMode} onListening={updateListening} onDraft={setDirty} error={answer.isError ? (errorText(answer.error).includes('AI provider') ? 'Sorry, I lost my train of thought. Can we try that again?' : errorText(answer.error)) : undefined} controls={<>
          {<button type="button" className="button secondary small" disabled={mute.isPending}
            onClick={() => { if (!muted) stop(); mute.mutate(!muted) }}>
            {muted ? <Volume2 size={17} aria-hidden /> : <VolumeX size={17} aria-hidden />}
            {muted ? 'Unmute' : 'Mute'}
          </button>}
          <Camera suspended={ending || expired || muted || textOnly || Boolean(paused)} />
          <button type="button" className="button secondary small" disabled={thinking || expired || ending}
            onClick={() => requestConversation(paused ? 'resume interview' : 'take a break')}>{paused ? 'Resume interview' : 'Take a break'}</button>
          <button type="button" className="button end-control small" disabled={thinking || ending}
            aria-expanded={confirm} onClick={() => setConfirm(value => !value)}><PhoneOff size={17} aria-hidden /> End Interview</button>
        </>} />
      {complete.isError && <ErrorBox message={errorText(complete.error)} retry={() => complete.mutate()} />}
      {confirm && <div className="live-end"><div className="button-row"><p>{dirty ? 'End this interview and discard your unsent answer?' : 'End this interview and keep your submitted answers?'}</p>
        <button type="button" className="button secondary" disabled={complete.isPending} onClick={() => setConfirm(false)}>Continue interview</button>
        <button type="button" className="button danger" disabled={complete.isPending || answer.isPending} onClick={() => { stop(); complete.mutate() }}>
          {complete.isPending ? 'Ending…' : 'End and view report'}</button></div></div>}
      <ConversationTranscript turns={detail.conversation} name={persona.name} />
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
  const persona = personas[detail.interviewer_persona_id] ?? defaultPersona
  if (detail.status === 'completed') return <Navigate to={'/reports/' + detail.id} replace />
  return <>
    <PageHeading title="Live Interview" description={detail.role + ' · ' + detail.level + ' · ' + detail.difficulty}
      action={detail.source === 'mock' ? <DemoBadge /> : undefined} />
    {detail.status === 'ready' ? <div className="live-grid">
      <section className="card live-card"><h2>Ready to begin?</h2>
        <InterviewAvatar persona={persona} speaking={false} />
        <p className="mb-4">Your {detail.duration}-minute timer starts when the first question is ready.</p>
        {start.isError && <ErrorBox message={errorText(start.error)} retry={() => start.mutate()} />}
        <div className="button-row"><button className="button primary" disabled={start.isPending} onClick={() => start.mutate()}>
          {start.isPending ? 'Preparing questions…' : 'Begin interview'} <ArrowRight size={17} aria-hidden /></button>
          <Link className="button secondary" to="/interviews">Return to interviews</Link></div>
      </section><Progress data={detail} />
    </div> : <Active detail={detail} update={update} />}
  </>
}
