import { expect, it } from 'vitest'
import { selectVoice } from './voice'

function voice(name: string, lang = 'en-US', isDefault = false): SpeechSynthesisVoice {
  return { name, lang, voiceURI: name, default: isDefault, localService: true }
}

it('prioritizes exact language and matching persona even when a preferred voice differs', () => {
  const voices = [voice('Samantha', 'en-GB'), voice('Zira'), voice('David', 'en-US', true), voice('Daniel')]
  expect(selectVoice(voices, 'en-US', 'female', 'David')).toEqual({ voice: voices[1], fallback: false })
  expect(selectVoice(voices, 'en-US', 'male', 'Daniel')).toEqual({ voice: voices[3], fallback: false })
  expect(selectVoice(voices, 'en-AU', 'female').voice?.name).toBe('Samantha')
})

it('flags a fallback without interpreting female as male or assuming a language match', () => {
  const voices = [voice('Generic female', 'hi-IN')]
  expect(selectVoice(voices, 'hi-IN', 'male')).toEqual({ voice: voices[0], fallback: true })
  expect(selectVoice(voices, 'fr-FR', 'female')).toEqual({ voice: undefined, fallback: true })
})
