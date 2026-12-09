import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { useState } from 'react'
import { afterEach, expect, it, vi } from 'vitest'
import { defaultVoice } from '../services/voice'
import type { PersonaPreference } from '../services/personas'
import { PersonaPicker } from './PersonaPicker'

afterEach(() => { cleanup(); vi.unstubAllGlobals() })

function Picker() {
  const [value, setValue] = useState<PersonaPreference>('random')
  return <PersonaPicker value={value} onChange={setValue} voice={defaultVoice} />
}

it('selects one of four personas and previews the matching late-loaded voice', () => {
  const spoken = vi.fn()
  const cancel = vi.fn()
  const voices: SpeechSynthesisVoice[] = []
  class Utterance {
    constructor(public text: string) {}
  }
  const fake = Object.assign(new EventTarget(), { getVoices: () => voices, speak: spoken, cancel })
  vi.stubGlobal('speechSynthesis', fake)
  vi.stubGlobal('SpeechSynthesisUtterance', Utterance)
  const view = render(<Picker />)
  const select = screen.getByRole('combobox', { name: 'AI interviewer' })
  expect(screen.getAllByRole('option')).toHaveLength(5)
  expect(screen.queryByRole('button', { name: 'Play sample voice' })).toBeNull()
  fireEvent.change(select, { target: { value: 'sofia' } })
  expect(screen.getByRole('heading', { name: 'Sofia' })).toBeTruthy()
  voices.push({ name: 'Jenny', voiceURI: 'Jenny', lang: 'en-US', default: false, localService: true })
  act(() => { fake.dispatchEvent(new Event('voiceschanged')) })
  fireEvent.click(screen.getByRole('button', { name: 'Play sample voice' }))
  expect(spoken).toHaveBeenCalledWith(expect.objectContaining({ text: expect.stringContaining('Sofia'), voice: voices[0] }))
  view.unmount()
  expect(cancel).toHaveBeenCalled()
})

it('announces fallback when no matching voice exists', () => {
  vi.stubGlobal('speechSynthesis', Object.assign(new EventTarget(), { getVoices: () => [], speak: vi.fn(), cancel: vi.fn() }))
  vi.stubGlobal('SpeechSynthesisUtterance', class {})
  render(<Picker />)
  fireEvent.change(screen.getByRole('combobox'), { target: { value: 'daniel' } })
  fireEvent.click(screen.getByRole('button', { name: 'Play sample voice' }))
  expect(screen.getByRole('status').textContent).toContain('A matching interviewer voice is unavailable')
})
