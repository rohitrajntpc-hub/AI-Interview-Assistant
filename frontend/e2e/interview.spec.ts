import { randomUUID } from 'node:crypto'
import AxeBuilder from '@axe-core/playwright'
import { expect, test, type Page } from '@playwright/test'

function resumePDF() {
  const stream = 'BT /F1 12 Tf 16 TL 20 700 Td (Ada Lovelace) Tj T* (Skills: Python, SQL) Tj ET'
  const objects = [
    '<< /Type /Catalog /Pages 2 0 R >>',
    '<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
    '<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>',
    '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
    '<< /Length ' + stream.length + ' >>\nstream\n' + stream + '\nendstream',
  ]
  let data = '%PDF-1.4\n'
  const entries = ['0000000000 65535 f \n']
  objects.forEach((object, index) => {
    entries.push(String(data.length).padStart(10, '0') + ' 00000 n \n')
    data += String(index + 1) + ' 0 obj\n' + object + '\nendobj\n'
  })
  return Buffer.from(data + 'xref\n0 6\n' + entries.join('') +
    'trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n' + data.length + '\n%%EOF\n')
}

async function checkAccessibility(page: Page) {
  const scanned = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']).analyze()
  expect(scanned.violations.map(item => ({ id: item.id, nodes: item.nodes.map(node => node.target) }))).toEqual([])
}

async function captureResponsive(page: Page, screen: string, outputPath: (name: string) => string) {
  for (const width of [1280, 768, 360]) {
    await page.setViewportSize({ width, height: 960 })
    await page.evaluate(() => window.scrollTo(0, 0))
    await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
    await checkAccessibility(page)
    await page.screenshot({ path: outputPath(screen + '-' + width + '.png'), fullPage: true, animations: 'disabled' })
  }
}

for (const persona of [{ id: 'sofia', name: 'Sofia', gender: 'female' }, { id: 'alex', name: 'Alex', gender: 'male' }]) {
test('registers, resumes and downloads feedback with ' + persona.name + ' (' + persona.gender + ')', async ({ page, context }, info) => {
  const failures: string[] = []
  page.on('pageerror', error => failures.push(error.message))
  page.on('console', message => {
    if (message.type() !== 'error') return
    if (message.location().url.endsWith('/auth/refresh') && message.text().includes('401')) return
    failures.push(message.text())
  })
  page.on('response', response => {
    if (response.status() < 400 || response.status() === 401 && response.url().endsWith('/auth/refresh')) return
    failures.push(response.status() + ' ' + new URL(response.url()).pathname)
  })
  page.on('requestfailed', request => {
    if (request.failure()?.errorText !== 'net::ERR_ABORTED') failures.push(request.failure()?.errorText ?? 'Request failed')
  })
  const password = 'interview-e2e-password'
  const email = 'e2e-' + randomUUID() + '@example.com'
  await context.grantPermissions(['camera'], { origin: 'http://localhost:5180' })
  await page.goto('/dashboard')
  await expect(page).toHaveURL(/\/login$/)
  await page.getByRole('link', { name: 'Create an account' }).click()
  await page.getByLabel('Full name').fill('Ada Lovelace')
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Password').fill(password)
  await page.getByRole('button', { name: 'Create account' }).click()
  await expect(page.getByRole('status')).toHaveText(/You can sign in/)
  await page.getByRole('link', { name: 'Sign in', exact: true }).click()
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Password').fill(password)
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  try {
    await expect(page.getByRole('heading', { name: 'Welcome back, Ada' })).toBeVisible()
    await expect(page.getByText('Demo mode – not real AI evaluation').first()).toBeVisible()
    await expect(page.getByText('Your practice sessions will appear here.')).toBeVisible()
    await checkAccessibility(page)
    await page.getByRole('link', { name: 'Start an interview' }).click()
    await page.getByLabel('Role').selectOption('Python')
    await page.getByRole('combobox', { name: 'AI interviewer' }).selectOption(persona.id)
    await expect(page.getByRole('heading', { name: persona.name, exact: true })).toBeVisible()
    await expect(page.getByRole('button', { name: 'Play sample voice' })).toBeVisible()
    await captureResponsive(page, 'setup', name => info.outputPath(name))
    await page.getByLabel('Duration').selectOption('10')
    await page.getByLabel('Resume PDF').setInputFiles({ name: 'Ada.pdf', mimeType: 'application/pdf', buffer: resumePDF() })
    await page.getByRole('button', { name: 'Upload resume' }).click()
    await expect(page.getByText('Resume uploaded.')).toBeVisible()
    await expect.poll(() => page.getByRole('combobox', { name: 'Resume', exact: true }).evaluate(
      (value: HTMLSelectElement) => value.selectedOptions[0]?.text
    )).toBe('Ada.pdf')
    await page.getByRole('button', { name: 'Create interview' }).click()
    await expect(page).toHaveURL(/\/interview\/[a-f0-9-]+$/)
    await page.getByRole('button', { name: 'Begin interview' }).click()
    await expect(page.getByRole('list', { name: 'Conversation history' }).getByText(/tell me about yourself/)).toBeVisible()
    await expect(page.getByRole('heading', { name: persona.name + ' AI Interviewer' })).toBeVisible()
    await page.getByRole('button', { name: 'Mute', exact: true }).click()
    await expect(page.getByRole('button', { name: 'Unmute', exact: true })).toBeEnabled()
    await page.reload()
    await expect(page.getByRole('button', { name: 'Unmute', exact: true })).toBeVisible()
    await page.getByRole('button', { name: 'Unmute', exact: true }).click()
    await expect(page.getByRole('button', { name: 'Mute', exact: true })).toBeEnabled()
    await captureResponsive(page, 'live', name => info.outputPath(name))
    await page.getByRole('button', { name: 'Turn On camera' }).click()
    await expect(page.locator('video')).toBeVisible()
    await page.getByRole('button', { name: 'Turn Off camera' }).click()
    await expect(page.locator('video')).toHaveCount(0)
    await page.getByRole('button', { name: 'Switch to Text' }).click()
    await expect(page.getByLabel('Your Response')).toBeFocused()
    await expect(page.getByRole('button', { name: 'Speak', exact: true })).toHaveCount(0)
    await page.getByRole('button', { name: 'Switch to Voice' }).click()
    await expect(page.getByRole('button', { name: 'Speak', exact: true })).toBeVisible()
    await page.getByLabel('Your Response').fill('I have built services in Python and helped my team improve our test coverage.')
    if (persona.id === 'sofia') {
      await page.setViewportSize({ width: 1280, height: 960 })
      await page.getByRole('link', { name: 'My Interviews', exact: true }).click()
      await expect(page.getByRole('alertdialog', { name: 'Leave this interview?' })).toBeVisible()
      await page.getByRole('button', { name: 'Keep editing' }).click()
      await expect(page.getByLabel('Your Response')).toHaveValue(/I have built services/)
      await page.getByRole('button', { name: 'Switch to Text' }).click()
    }
    if (persona.id === 'alex') {
      const session = await context.request.post('http://localhost:8010/auth/refresh')
      expect(session.ok()).toBeTruthy()
      const headers = { Authorization: 'Bearer ' + (await session.json()).access_token }
      const url = 'http://localhost:8010' + new URL(page.url()).pathname.replace('/interview/', '/interviews/')
      const active = await (await context.request.get(url, { headers })).json()
      const data = { question_id: active.current_question.id, text: await page.getByLabel('Your Response').inputValue() }
      const duplicate = await Promise.all([
        context.request.post(url + '/answer', { headers, data }),
        context.request.post(url + '/answer', { headers, data }),
      ])
      expect(await Promise.all(duplicate.map(reply => reply.json().then(result => result.answered_questions)))).toEqual([1, 1])
      page.once('dialog', dialog => dialog.accept())
      await page.reload({ waitUntil: 'domcontentloaded' })
    } else {
      await page.getByRole('button', { name: 'Send Answer' }).click()
    }
    await expect(page.getByText('Technical · Question 2')).toBeVisible()
    if (persona.id === 'sofia') await expect(page.getByRole('button', { name: 'Switch to Voice' })).toBeVisible()
    await page.reload()
    await expect(page.getByText('Technical · Question 2')).toBeVisible()
    await page.getByLabel('Your Response').fill('I use generators for lazy iteration, wrap I/O with error handling, and test empty input.')
    await page.getByRole('button', { name: 'Send Answer' }).click()
    await expect(page.getByText('Follow-up · Question 3')).toBeVisible()
    await page.getByRole('button', { name: 'End Interview', exact: true }).click()
    await page.getByRole('button', { name: 'End and view report' }).click()
    await expect(page.getByRole('heading', { name: 'Interview Completed!' })).toBeVisible()
    await expect(page.getByText('Thanks for practicing with me.', { exact: false })).toContainText(persona.name)

    const downloadPromise = page.waitForEvent('download')
    await page.getByRole('button', { name: 'Download PDF' }).click()
    const download = await downloadPromise
    expect(download.suggestedFilename()).toMatch(/^interview-feedback-.*\.pdf$/)
    expect(await download.failure()).toBeNull()
    await download.saveAs(info.outputPath('report.pdf'))
    await page.getByText('Question 2 · technical').click()
    await expect(page.locator('.candidate-answer').filter({ hasText: /^I use generators for lazy iteration/ })).toBeVisible()
    await captureResponsive(page, 'report', name => info.outputPath(name))
    await page.getByRole('button', { name: 'Open navigation' }).click()
    await expect(page.getByRole('navigation', { name: 'Main navigation' })).toBeVisible()
    await page.keyboard.press('Escape')
    await expect(page.getByRole('button', { name: 'Open navigation' })).toBeFocused()
    await page.getByRole('link', { name: 'Try Again' }).click()
    await expect(page.getByLabel('Role')).toHaveValue('Python')
    await expect(page.getByRole('combobox', { name: 'AI interviewer' })).toHaveValue(persona.id)
    await page.goto('/dashboard')
    await expect(page.getByRole('button', { name: 'Notifications, interview activity available' })).toBeVisible()
    await expect(page.getByText('Average score', { exact: true })).toBeVisible()
    await captureResponsive(page, 'dashboard', name => info.outputPath(name))
    if (persona.id === 'sofia') {
      for (const [href, label, screen] of [
        ['/interviews', 'My Interviews', 'history'], ['/profile', 'Profile', 'profile'], ['/settings', 'Settings', 'settings'],
      ]) {
        await page.setViewportSize({ width: 1280, height: 960 })
        await page.getByRole('navigation', { name: 'Main navigation' }).locator('a[href="' + href + '"]').click()
        await expect(page.getByRole('heading', { name: label, exact: true })).toBeVisible()
        await captureResponsive(page, screen, name => info.outputPath(name))
      }
      await page.setViewportSize({ width: 1280, height: 960 })
      const nav = page.getByRole('navigation', { name: 'Main navigation' })
      await nav.getByRole('link', { name: 'Feedback Reports' }).click()
      await expect(page.getByRole('heading', { name: 'Feedback Reports', exact: true })).toBeVisible()
      await nav.getByRole('link', { name: 'Dashboard' }).click()
      await expect(page.getByRole('heading', { name: 'Welcome back, Ada' })).toBeVisible()
      await expect(nav.getByRole('link', { name: 'Dashboard' })).toHaveClass(/active/)
      await page.getByRole('button', { name: 'Notifications, interview activity available' }).click()
      await page.getByRole('link', { name: 'Feedback available' }).click()
      await expect(page.getByRole('heading', { name: 'Interview Completed!' })).toBeVisible()
      await page.getByRole('link', { name: 'Your profile' }).click()
      await expect(page.getByRole('heading', { name: 'Profile', exact: true })).toBeVisible()
      await nav.getByRole('link', { name: 'Start Interview' }).click()
      await expect(page).toHaveURL(/\/interviews\/new$/)
      await nav.getByRole('link', { name: 'Dashboard' }).click()
      await page.getByRole('link', { name: 'Start Now' }).click()
      await expect(page).toHaveURL(/\/interviews\/new$/)
      await page.getByRole('button', { name: 'Sign out' }).click()
      await expect(page).toHaveURL(/\/login$/)
      await context.clearCookies()
      await page.goto('/interviews/new?entry=deep-link')
      await expect(page).toHaveURL(/\/login$/)
      await page.getByLabel('Email').fill(email)
      await page.getByLabel('Password').fill(password)
      await page.getByRole('button', { name: 'Sign in', exact: true }).click()
      await expect(page).toHaveURL(/\/interviews\/new\?entry=deep-link$/)
    }
    expect(failures).toEqual([])
  } finally {
    const refreshed = await context.request.post('http://localhost:8010/auth/refresh')
    if (refreshed.ok()) {
      const token = (await refreshed.json()).access_token
      await context.request.delete('http://localhost:8010/auth/me', {
        headers: { Authorization: 'Bearer ' + token }, data: { password },
      })
    }
  }
})
}
