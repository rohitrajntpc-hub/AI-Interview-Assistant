import { useEffect, useRef, useState, type FormEvent } from 'react'
import { KeyRound, Save, Trash2, UserRound, Volume2 } from 'lucide-react'
import { ErrorBox, PageHeading } from '../components/UI'
import { ResumeManager } from '../components/ResumeManager'
import { PersonaOptions } from '../components/PersonaPicker'
import { useInterviewerVoice } from '../hooks/useInterviewerVoice'
import { defaultPersona, isPersonaPreference, personas } from '../services/personas'
import { useAuth } from '../context/Auth'
import { api, errorText, setToken, type Profile } from '../services/api'

const languages = [['en-US', 'English (US)'], ['en-GB', 'English (UK)'], ['en-IN', 'English (India)'],
  ['hi-IN', 'Hindi'], ['es-ES', 'Spanish'], ['fr-FR', 'French'], ['de-DE', 'German']]

export function Account({ settings = false }: { settings?: boolean }) {
  const { user, setUser } = useAuth()
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState(false)
  const [confirmDelete, setConfirmDelete] = useState(false)
  const [voices, setVoices] = useState<SpeechSynthesisVoice[]>([])
  const speech = useInterviewerVoice()
  const form = useRef<HTMLFormElement>(null)


  useEffect(() => {
    const synthesis = window.speechSynthesis
    if (!synthesis) return
    function load() { setVoices(synthesis.getVoices()) }
    load()
    synthesis.addEventListener('voiceschanged', load)
    return () => synthesis.removeEventListener('voiceschanged', load)
  }, [])
  if (!user) return null

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const fields = new FormData(event.currentTarget)
    const values = settings ? {
      ...Object.fromEntries(fields), voice_rate: Number(fields.get('voice_rate')),
      voice_pitch: Number(fields.get('voice_pitch')), voice_muted: fields.has('voice_muted'),
    } : Object.fromEntries(fields)
    setError(''); setMessage(''); setBusy(true)
    try {
      setUser((await api.patch<Profile>('/auth/me', values)).data)
      setMessage(settings ? 'Settings saved.' : 'Profile saved.')
    } catch (err) { setError(errorText(err)) }
    finally { setBusy(false) }
  }

  async function remove(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const password = new FormData(event.currentTarget).get('password')
    setError(''); setMessage(''); setBusy(true)
    try {
      await api.delete('/auth/me', { data: { password } })
      setToken()
      setUser(null)
    } catch (err) { setError(errorText(err)) }
    finally { setBusy(false) }
  }

  return <>
    <PageHeading title={settings ? 'Settings' : 'Profile'}
      description={settings ? 'Manage voice, language, appearance, and account data.' : 'Manage your personal information.'} />
    {error && <ErrorBox message={error} />}
    {message && <p className="notice" role="status">{message}</p>}
    <div className="account-grid">
      <section className="card">
        <div className="section-head"><h2>{settings ? <><Volume2 size={21} aria-hidden /> Preferences</> : <><UserRound size={20} aria-hidden /> Personal details</>}</h2></div>
        <form ref={form} onSubmit={save} className="form-stack" key={settings ? 'preferences' : 'profile'}>
          {settings ? <>
            <label>Voice<select name="voice" defaultValue={user.voice}>
              <option value="">Browser default</option>
              {user.voice && !voices.some(voice => voice.voiceURI === user.voice) && <option value={user.voice}>{user.voice}</option>}
              {voices.map(voice => <option key={voice.voiceURI} value={voice.voiceURI}>{voice.name} ({voice.lang})</option>)}
            </select></label>
            <label>Language<select name="language" defaultValue={user.language}>
              {languages.map(([code, language]) => <option key={code} value={code}>{language}</option>)}
            </select></label>
            <label>Default AI interviewer<select name="default_interviewer_persona" defaultValue={user.default_interviewer_persona}><PersonaOptions /></select></label>
            <div className="setup-fields">
              <label>Voice speed<input type="number" name="voice_rate" min={0.5} max={2} step={0.05} required defaultValue={user.voice_rate} /></label>
              <label>Voice pitch<input type="number" name="voice_pitch" min={0} max={2} step={0.05} required defaultValue={user.voice_pitch} /></label>
            </div>
            <label className="voice-checkbox"><input type="checkbox" name="voice_muted" defaultChecked={user.voice_muted} /> Mute interviewer by default</label>
            <button className="button secondary self-start" type="button" onClick={() => {
              if (!form.current?.reportValidity()) return
              const fields = new FormData(form.current)
              const selection = String(fields.get('default_interviewer_persona'))
              const persona = isPersonaPreference(selection) && selection !== 'random' ? personas[selection] : defaultPersona
              speech.play('Hello, I’m ' + persona.name + ', your AI interviewer.', persona, {
                language: String(fields.get('language')), voice: String(fields.get('voice')),
                voice_rate: Number(fields.get('voice_rate')), voice_pitch: Number(fields.get('voice_pitch')),
                voice_muted: fields.has('voice_muted'),
              }, true)
            }}><Volume2 size={17} aria-hidden /> Test voice</button>
            {speech.notice && <p className="voice-notice" role="status">{speech.notice}</p>}
            <label>Theme<select name="theme" defaultValue={user.theme}><option value="light">Light</option><option value="dark">Dark</option><option value="system">System</option></select></label>
          </> : <>
            <label>Full name<input required maxLength={100} name="name" defaultValue={user.name} autoComplete="name" /></label>
            <label>Email<input value={user.email} readOnly type="email" /></label>
          </>}
          <button className="button primary self-start" disabled={busy}><Save size={17} aria-hidden /> Save changes</button>
        </form>
      </section>
      {!settings && <ResumeManager />}
      {settings && <section className="card">
        <div className="section-head"><h2><KeyRound size={20} aria-hidden /> Account data</h2></div>
        <p>Deleting your account permanently removes your profile and interview history.</p>
        {!confirmDelete ? <button className="button danger mt-4" onClick={() => setConfirmDelete(true)}>
          <Trash2 size={17} aria-hidden /> Delete account</button> :
          <form className="form-stack mt-4" onSubmit={remove}>
            <label>Confirm your password<input type="password" name="password" required minLength={8} autoComplete="current-password" /></label>
            <div className="button-row"><button className="button secondary" type="button" onClick={() => setConfirmDelete(false)}>Cancel</button>
              <button className="button danger" disabled={busy}>Permanently delete</button></div>
          </form>}
      </section>}
    </div>
  </>
}
