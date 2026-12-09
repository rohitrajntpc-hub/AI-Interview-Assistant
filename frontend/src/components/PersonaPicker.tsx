import { Shuffle, Volume2 } from 'lucide-react'
import { InterviewAvatar } from './InterviewAvatar'
import { useInterviewerVoice } from '../hooks/useInterviewerVoice'
import { isPersonaPreference, personas, type Persona, type PersonaPreference } from '../services/personas'
import type { VoiceSettings } from '../services/voice'

export function PersonaOptions() {
  return <>
    <option value="random">No preference</option>
    {Object.values(personas).map(persona =>
      <option key={persona.id} value={persona.id}>{persona.name} — {persona.gender}, {persona.style}</option>)}
  </>
}

export function PersonaPicker({ value, onChange, voice }: { value: PersonaPreference; onChange: (value: PersonaPreference) => void; voice: VoiceSettings }) {
  const speech = useInterviewerVoice()
  const persona: Persona | undefined = value === 'random' ? undefined : personas[value]
  return <div className="persona-picker">
    <label>AI interviewer<select value={value} onChange={event => {
      const selected = event.target.value
      if (isPersonaPreference(selected)) { speech.stop(); onChange(selected) }
    }}><PersonaOptions /></select></label>
    <div className="persona-preview">
      {persona ? <InterviewAvatar persona={persona} speaking={speech.speaking} compact /> :
        <span className="persona-shuffle"><Shuffle size={26} aria-hidden /></span>}
      <div>
        <h3>{persona?.name ?? 'No preference'}</h3>
        <p>{persona?.bio ?? 'The interview will select an interviewer when you create the session.'}</p>
        {persona && <button type="button" className="button secondary small" onClick={() =>
          speech.play('Hello, I’m ' + persona.name + ', your AI interviewer. Let’s get started.', persona, voice, true)}>
          <Volume2 size={16} aria-hidden /> Play sample voice
        </button>}
      </div>
    </div>
    {speech.notice && persona && <p className="voice-notice" role="status">{speech.notice}</p>}
  </div>
}
