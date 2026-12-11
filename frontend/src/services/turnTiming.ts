export function endOfSpeechDelay(raw: string | undefined) {
  const ms = Number(raw)
  return Number.isFinite(ms) && ms >= 1500 && ms <= 2500 ? ms : 1800
}

export function thinkingDelay(random = Math.random) {
  return 300 + Math.floor(random() * 601)
}

export function createTurnTiming(notice: (value: 'patience' | 'repeat') => void, finish: () => void, endMs: number) {
  let end: ReturnType<typeof setTimeout> | undefined

  function activity() {
    clearTimeout(wait)
    clearTimeout(repeat)
    clearTimeout(end)
  }

  const wait = setTimeout(() => notice('patience'), 8000)
  const repeat = setTimeout(() => notice('repeat'), 20000)

  return {
    activity,
    cancel: activity,
    speechEnded() {
      activity()
      end = setTimeout(finish, endMs)
    },
  }
}
