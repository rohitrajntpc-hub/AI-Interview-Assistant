import { useEffect, useRef, useState } from 'react'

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

export function useSpeechRecognition(language: string, append: (words: string) => void) {
  const browser = window as SpeechWindow
  const Constructor = browser.SpeechRecognition ?? browser.webkitSpeechRecognition
  const active = useRef<Recognition | null>(null)
  const lastSpeech = useRef<number>()
  const pauses = useRef(0)
  const [listening, setListening] = useState(false)
  const [interim, setInterim] = useState('')
  const [error, setError] = useState('')

  useEffect(() => () => {
    if (active.current) {
      active.current.onend = null
      active.current.onresult = null
      active.current.onerror = null
      active.current.abort()
    }
    active.current = null
  }, [])

  function start() {
    if (active.current || !Constructor) return
    setError('')
    lastSpeech.current = undefined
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
        if (item.isFinal) final.push(item[0].transcript.trim())
        else partial += item[0].transcript
      }
      if (final.length) append(final.join(' '))
      setInterim(partial)
    }
    recognition.onerror = ({ error }) => {
      if (error !== 'aborted') setError(
        error === 'not-allowed' ? 'Microphone permission was denied. Allow access or switch to typing.' :
          'Speech recognition stopped. Try again or type your answer.',
      )
    }
    recognition.onend = () => { active.current = null; setListening(false); setInterim('') }
    try {
      active.current = recognition
      recognition.start()
      setListening(true)
    } catch {
      active.current = null
      setError('Could not start the microphone. You can type your answer.')
    }
  }

  function stop() { active.current?.stop() }

  return { supported: Boolean(Constructor), listening, interim, error, pauses, start, stop }
}
