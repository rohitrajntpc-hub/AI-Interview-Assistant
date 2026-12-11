import { useCallback, useEffect, useRef, useState } from 'react'
import { speechSentences, voiceVariation } from '../services/speechText'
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
    const sentences = speechSentences(text)
    function speakSentence(index: number) {
      if (!synthesis || index === sentences.length) {
        current.current = undefined
        setSpeaking(false)
        return
      }
      const utterance = new SpeechSynthesisUtterance(sentences[index])
      utterance.lang = selection.voice?.lang ?? settings.language
      const tune = voiceVariation(index, settings.voice_rate, settings.voice_pitch, persona.style)
      utterance.rate = tune.rate
      utterance.pitch = tune.pitch
      if (selection.voice) utterance.voice = selection.voice
      utterance.onstart = () => { if (current.current === utterance) setSpeaking(true) }
      utterance.onend = () => { if (current.current === utterance) speakSentence(index + 1) }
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
        setSpeaking(false)
        setNotice('Voice playback is unavailable. You can read the text on screen.')
      }
    }
    speakSentence(0)
  }, [synthesis, stop])

  return { play, stop, speaking, notice }
}
