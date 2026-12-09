import { useCallback, useEffect, useRef, useState } from 'react'
import type { Persona } from '../services/personas'
import { selectVoice, type VoiceSettings } from '../services/voice'

export function useInterviewerVoice() {
  const synthesis = typeof window === 'undefined' ? undefined : window.speechSynthesis
  const available = useRef<SpeechSynthesisVoice[]>([])
  const current = useRef<SpeechSynthesisUtterance>()
  const [speaking, setSpeaking] = useState(false)
  const [notice, setNotice] = useState('')

  const stop = useCallback(() => {
    if (current.current) {
      current.current.onstart = null
      current.current.onend = null
      current.current.onerror = null
      current.current = undefined
      synthesis?.cancel()
    }
    setSpeaking(false)
  }, [synthesis])

  useEffect(() => {
    if (!synthesis) return
    const load = () => { available.current = synthesis.getVoices() }
    load()
    synthesis.addEventListener('voiceschanged', load)
    window.addEventListener('pagehide', stop)
    return () => {
      synthesis.removeEventListener('voiceschanged', load)
      window.removeEventListener('pagehide', stop)
      stop()
    }
  }, [synthesis, stop])

  const play = useCallback((text: string, persona: Persona, settings: VoiceSettings, sample = false) => {
    stop()
    setNotice('')
    if (!synthesis || typeof SpeechSynthesisUtterance === 'undefined') {
      setNotice('Voice playback is unavailable in this browser.')
      return
    }
    if (settings.voice_muted && !sample) return
    const voices = available.current.length ? available.current : synthesis.getVoices()
    const selection = selectVoice(voices, settings.language, persona.gender, settings.voice)
    if (selection.fallback) setNotice('A matching interviewer voice is unavailable. Using the browser’s available voice.')
    const utterance = new SpeechSynthesisUtterance(text)
    utterance.lang = selection.voice?.lang ?? settings.language
    utterance.rate = settings.voice_rate
    utterance.pitch = settings.voice_pitch
    if (selection.voice) utterance.voice = selection.voice
    utterance.onstart = () => { if (current.current === utterance) setSpeaking(true) }
    utterance.onend = () => {
      if (current.current !== utterance) return
      current.current = undefined
      setSpeaking(false)
    }
    utterance.onerror = event => {
      if (current.current !== utterance) return
      current.current = undefined
      setSpeaking(false)
      if (event.error !== 'canceled' && event.error !== 'interrupted') {
        setNotice('Voice playback is unavailable. You can read the text on screen.')
      }
    }
    current.current = utterance
    try {
      synthesis.speak(utterance)
    } catch {
      current.current = undefined
      setNotice('Voice playback is unavailable. You can read the text on screen.')
    }
  }, [synthesis, stop])

  return { play, stop, speaking, notice }
}
