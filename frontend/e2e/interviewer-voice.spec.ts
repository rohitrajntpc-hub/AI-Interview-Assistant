import { randomUUID } from 'node:crypto'
import { expect, test } from '@playwright/test'

declare global { interface Window { mediaProbe: Probe } }

type Probe = { spoken: string[]; cancellations: number; microphones: number; releases: number; finish: (words?: string) => void }

for (const persona of ['daniel', 'sofia']) {
test('turn-taking, silence and speech cancellation with ' + persona, async ({ page, context }) => {
  await page.clock.install()
  await page.addInitScript(() => {
    const probe: Probe = { spoken: [], cancellations: 0, microphones: 0, releases: 0, finish: () => {} }
    class Recognition {
      onend?: () => void
      onspeechstart?: () => void
      onspeechend?: () => void
      onresult?: (event: { resultIndex: number; results: { isFinal: boolean; 0: { transcript: string } }[] }) => void
      start() {
        probe.microphones++
        probe.finish = words => {
          if (!words) { this.stop(); return }
          this.onspeechstart?.()
          this.onresult?.({ resultIndex: 0, results: [{ isFinal: true, 0: { transcript: words } }] })
          this.onspeechend?.()
        }
      }
      stop() { probe.releases++; this.onend?.() }
      abort() { probe.releases++ }
    }
    const synth = Object.assign(new EventTarget(), {
      getVoices: () => [],
      speak: (item: SpeechSynthesisUtterance) => {
        probe.spoken.push(item.text)
        item.onstart?.(new SpeechSynthesisEvent('start', { utterance: item }))
      },
      cancel: () => { probe.cancellations++ },
    })
    Object.defineProperty(window, 'speechSynthesis', { value: synth, configurable: true })
    Object.defineProperty(window, 'SpeechRecognition', { value: Recognition, configurable: true })
    Object.defineProperty(window, 'mediaProbe', { value: probe })
    Object.defineProperty(navigator.mediaDevices, 'getUserMedia', { value: async () => {
      throw new DOMException('Permission denied', 'NotAllowedError')
    } })
  })
  const read = () => page.evaluate(() => window.mediaProbe.cancellations)
  const password = 'voice-e2e-long-password'
  const email = randomUUID() + '@example.com'
  const api = 'http://localhost:8010'
  const registered = await context.request.post(api + '/auth/register', { data: { name: 'Voice test', email, password } })
  expect(registered.status()).toBe(202)
  const auth = await context.request.post(api + '/auth/login', { data: { email, password } })
  expect(auth.status()).toBe(200)
  const headers = { Authorization: 'Bearer ' + (await auth.json()).access_token }
  const setup = await context.request.post(api + '/interviews/create', {
    headers, data: { role: 'Python', level: 'Entry', difficulty: 'Medium', duration: 10, interviewer_persona_id: persona },
  })
  expect(setup.status()).toBe(201)
  const path = '/interview/' + (await setup.json()).id
  try {
    await page.goto(path)
    await page.getByRole('button', { name: 'Begin interview' }).click()
    await expect(page.getByText('Speaking', { exact: true })).toBeVisible()
    await expect(page.getByText('A matching interviewer voice is unavailable.', { exact: false })).toBeVisible()
    const beforeRecord = await read()
    await page.getByRole('button', { name: 'Speak', exact: true }).click()
    await expect.poll(read).toBeGreaterThan(beforeRecord)
    await expect(page.getByText('Interviewer is listening')).toBeVisible()
    await page.clock.runFor(8000)
    await expect(page.getByText(/Take your time, I.m here/)).toBeVisible()
    await page.clock.runFor(12000)
    await expect(page.getByRole('button', { name: 'Repeat the question' })).toBeVisible()

    await page.evaluate(() => window.mediaProbe.finish())
    await expect(page.getByText(/Sorry, I didn.t catch that/)).toBeVisible()
    await page.getByRole('button', { name: 'Speak', exact: true }).click()
    await page.evaluate(() => window.mediaProbe.finish('I built a service in Python.'))
    await expect(page.getByLabel('Your Response')).toHaveValue('I built a service in Python.')
    await expect(page.getByRole('button', { name: 'Send Answer' })).toBeDisabled()
    await page.clock.runFor(1900)
    await expect(page.getByRole('button', { name: 'Send Answer' })).toBeEnabled()
    await page.getByLabel('Your Response').fill('I built a Python service and tested it.')
    let streamed = false
    let fallback = false
    const answerPath = '**/interviews/*/answer'
    if (persona === 'daniel') {
      await page.route(answerPath, async route => {
        if (route.request().headers().accept === 'text/event-stream') {
          const saved = await route.fetch()
          expect(saved.headers()['content-type']).toContain('text/event-stream')
          streamed = true
          await route.fulfill({ status: 200, contentType: 'text/event-stream', body: 'event: working\ndata: {}\n\n' })
          return
        }
        fallback = true
        await route.continue()
      })
    }
    await page.getByRole('button', { name: 'Send Answer' }).click()
    await expect(page.getByText('Technical · Question 2')).toBeVisible()
    if (persona === 'daniel') {
      expect(streamed && fallback).toBe(true)
      await page.unroute(answerPath)
      await expect(page.getByRole('list', { name: 'Conversation history' })
        .getByText('I built a Python service and tested it.', { exact: true })).toHaveCount(1)
    }

    const draft = 'I would check how generators handle exhaustion.'
    await page.getByLabel('Your Response').fill(draft)
    await page.getByRole('button', { name: 'Take a break' }).click()
    await expect(page.getByText('Paused', { exact: true })).toBeVisible()
    const timer = page.getByLabel('Time remaining')
    const remaining = await timer.textContent()
    await page.clock.runFor(3000)
    await expect(timer).toHaveText(remaining ?? '')
    await page.getByRole('button', { name: 'Resume interview' }).click()
    await expect(page.getByText('In Progress', { exact: true })).toBeVisible()
    await expect(page.getByLabel('Your Response')).toHaveValue(draft)
    await page.getByLabel('Your Response').clear()

    const beforeMute = await read()
    await page.getByRole('button', { name: 'Mute', exact: true }).click()
    await expect.poll(read).toBeGreaterThan(beforeMute)
    await page.getByRole('button', { name: 'Unmute', exact: true }).click()
    await expect(page.getByText('Speaking', { exact: true })).toBeVisible()
    const beforeText = await read()
    await page.getByRole('button', { name: 'Switch to Text' }).click()
    await expect.poll(read).toBeGreaterThan(beforeText)
    await page.getByRole('button', { name: 'Turn On camera' }).isDisabled().then(disabled => expect(disabled).toBeTruthy())
    await page.getByRole('button', { name: 'Switch to Voice' }).click()
    await page.getByRole('button', { name: 'Turn On camera' }).click()
    await expect(page.getByText(/Camera permission was denied/)).toBeVisible()

    const beforeNavigation = await read()
    await page.getByRole('link', { name: 'My Interviews', exact: true }).click()
    await expect(page.getByRole('heading', { name: 'My Interviews', exact: true })).toBeVisible()
    await expect.poll(read).toBeGreaterThan(beforeNavigation)
    await page.getByRole('link', { name: 'Resume', exact: true }).click()
    await expect(page.getByText('Speaking', { exact: true })).toBeVisible()
    const beforeEnd = await read()
    await page.getByRole('button', { name: 'End Interview', exact: true }).click()
    await page.getByRole('button', { name: 'End and view report' }).click()
    await expect(page.getByRole('heading', { name: 'Interview Completed!' })).toBeVisible()
    await expect.poll(read).toBeGreaterThan(beforeEnd)
  } finally {
    await context.request.delete(api + '/auth/me', { headers, data: { password } })
  }
})
}
