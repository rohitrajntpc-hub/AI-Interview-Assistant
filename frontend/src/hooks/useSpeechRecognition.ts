import { useCallback, useEffect, useRef, useState } from 'react'

type SpeechResult = { isFinal: boolean; 0: { transcript: string } }
type Recognition = {
  continuous: boolean; interimResults: boolean; lang: string
  onresult: ((event: { resultIndex: number; results: ArrayLike<SpeechResult> }) => void) | null
  onerror: ((event: { error: string }) => void) | null
  onend: (() => void) | null
  onspeechstart: (() => void) | null
  onspeechend: (() => void) | null
  start: () => void; stop: () => void; abort: () => void
}
type SpeechWindow = Window & { SpeechRecognition?: new () => Recognition; webkitSpeechRecognition?: new () => Recognition }

function detach(recognition: Recognition) {
  recognition.onend = null
  recognition.onresult = null
  recognition.onerror = null
  recognition.onspeechstart = null
  recognition.onspeechend = null
}

const unclearSpeech = 'I didn’t catch that. Please repeat or type your answer.'

export function useSpeechRecognition(language: string, append: (words: string) => void) {
  const browser = window as SpeechWindow
  const Constructor = browser.SpeechRecognition ?? browser.webkitSpeechRecognition
  const active = useRef<Recognition | null>(null)
  const lastSpeech = useRef<number>()
  const pauses = useRef(0)
  const [listening, setListening] = useState(false)
  const [interim, setInterim] = useState('')
  const [error, setError] = useState('')

  const release = useCallback(() => {
    const recognition = active.current
    active.current = null
    if (!recognition) return
    detach(recognition)
    recognition.abort()
  }, [])
  const cancel = useCallback(() => {
    release()
    setListening(false)
    setInterim('')
  }, [release])
  useEffect(() => {
    window.addEventListener('pagehide', cancel)
    return () => { window.removeEventListener('pagehide', cancel); release() }
  }, [cancel, release])

  function start() {
    if (active.current || !Constructor) return
    setError('')
    lastSpeech.current = undefined
    let received = false
    let failed = false
    const recognition = new Constructor()
    recognition.lang = language
    recognition.continuous = true
    recognition.interimResults = true
    recognition.onspeechend = () => { lastSpeech.current = performance.now() }
    recognition.onspeechstart = () => {
      if (lastSpeech.current !== undefined) {
        pauses.current += Math.min(20, (performance.now() - lastSpeech.current) / 1000)
        lastSpeech.current = undefined
      }
    }
    recognition.onresult = event => {
      let partial = ''
      const final = []
      for (let index = event.resultIndex; index < event.results.length; index++) {
        const item = event.results[index]
        const words = item[0].transcript.trim()
        if (item.isFinal && words) final.push(words)
        else if (!item.isFinal) partial += item[0].transcript
      }
      if (final.length) { received = true; append(final.join(' ')) }
      setInterim(partial)
    }
    recognition.onerror = ({ error }) => {
      failed = true
      if (error === 'aborted') return
      const messages: Record<string, string> = {
        'not-allowed': 'Microphone permission was denied. Allow access or switch to typing.',
        'service-not-allowed': 'Speech recognition is blocked by this browser. You can type your answer.',
        'audio-capture': 'A microphone was not available. Connect one or type your answer.',
        'no-speech': unclearSpeech,
      }
      setError(messages[error] ?? 'Speech recognition stopped. Try again or type your answer.')
    }
    recognition.onend = () => {
      detach(recognition)
      active.current = null
      setListening(false)
      setInterim('')
      if (!received && !failed) setError(unclearSpeech)
    }
    try {
      active.current = recognition
      recognition.start()
      setListening(true)
    } catch {
      detach(recognition)
      active.current = null
      setError('Could not start the microphone. You can type your answer.')
    }
  }

  function stop() { active.current?.stop() }

  return { supported: Boolean(Constructor), listening, interim, error, pauses, start, stop, cancel }
}
