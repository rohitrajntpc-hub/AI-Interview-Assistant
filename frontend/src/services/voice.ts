import type { PersonaGender } from './personas'

export type VoiceSettings = { language: string; voice: string; voice_rate: number; voice_pitch: number; voice_muted: boolean }
export const defaultVoice: VoiceSettings = { language: 'en-US', voice: '', voice_rate: 1, voice_pitch: 1, voice_muted: false }

const names = {
  female: /\b(?:female|woman|zira|aria|jenny|samantha|victoria|susan|karen|serena|amelie|helena|katja|neerja)\b/i,
  male: /\b(?:male|man|david|mark|guy|daniel|alex|fred|jorge|thomas|ravi|stefan)\b/i,
}

export function selectVoice(voices: SpeechSynthesisVoice[], language: string, gender: PersonaGender, preferred?: string) {
  const locale = language.toLowerCase().replaceAll('_', '-')
  const primary = locale.split('-')[0]
  const exact = voices.filter(voice => voice.lang.toLowerCase().replaceAll('_', '-') === locale)
  const nearby = voices.filter(voice => voice.lang.toLowerCase().split(/[-_]/)[0] === primary)
  const matchesGender = (voice: SpeechSynthesisVoice) => names[gender].test(voice.name + ' ' + voice.voiceURI)
  const choose = (pool: SpeechSynthesisVoice[]) => pool.find(voice => voice.voiceURI === preferred)
    ?? pool.find(voice => voice.default) ?? pool[0]
  const match = choose(exact.filter(matchesGender)) ?? choose(nearby.filter(matchesGender))
  if (match) return { voice: match, fallback: false }
  return { voice: choose(exact) ?? choose(nearby), fallback: true }
}
