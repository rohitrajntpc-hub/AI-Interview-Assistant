import { expect, it } from 'vitest'
import { speechSentences, voiceVariation } from './speechText'

it('speaks short sentences without markdown, code, emojis, or scores', () => {
  const fence = String.fromCharCode(96).repeat(3)
  expect(speechSentences('**Okay.** 😀 ' + fence + 'private code' + fence + ' Your score was 8/10.'))
    .toEqual(['Okay.', 'I’ve put the code on screen.'])
  expect(voiceVariation(1, .5, 0, 'friendly')).toEqual({ rate: .5, pitch: 0 })
  expect(voiceVariation(2, 2, 2, 'strict')).toEqual({ rate: 2, pitch: 2 })
})
