import { afterEach, expect, it, vi } from 'vitest'
import { createTurnTiming, endOfSpeechDelay, thinkingDelay } from './turnTiming'

afterEach(() => vi.useRealTimers())

it('prompts silently at 8 and 20 seconds once per recording', () => {
  vi.useFakeTimers()
  const hint = vi.fn()
  const done = vi.fn()
  const timing = createTurnTiming(hint, done, 1800)
  vi.advanceTimersByTime(8000)
  expect(hint).toHaveBeenLastCalledWith('patience')
  vi.advanceTimersByTime(12000)
  expect(hint).toHaveBeenLastCalledWith('repeat')
  vi.advanceTimersByTime(100000)
  expect(hint).toHaveBeenCalledTimes(2)
  timing.cancel()
})

it('lets the candidate resume speaking and stops only after a full quiet interval', () => {
  vi.useFakeTimers()
  const hint = vi.fn()
  const done = vi.fn()
  const timing = createTurnTiming(hint, done, 1800)
  timing.activity()
  timing.speechEnded()
  vi.advanceTimersByTime(1000)
  timing.activity()
  vi.advanceTimersByTime(1000)
  expect(done).not.toHaveBeenCalled()
  timing.speechEnded()
  vi.advanceTimersByTime(1800)
  expect(done).toHaveBeenCalledOnce()
  expect(hint).not.toHaveBeenCalled()
  expect(endOfSpeechDelay('2200')).toBe(2200)
  expect(endOfSpeechDelay('500')).toBe(1800)
  expect(thinkingDelay(() => 0)).toBe(300)
  expect(thinkingDelay(() => .999)).toBe(900)
})
