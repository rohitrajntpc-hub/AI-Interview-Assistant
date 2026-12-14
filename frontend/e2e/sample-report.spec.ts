import { expect, test } from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'

test('recruiters can review a labelled sample without the API or an account', async ({ page }, testInfo) => {
  const apiRequests: string[] = []
  await page.route(/\/api\/|:8010\//, async route => {
    apiRequests.push(route.request().url())
    await route.abort()
  })
  await page.setViewportSize({ width: 360, height: 900 })
  await page.goto('/demo')
  await expect(page.getByRole('heading', { name: 'Sample Interview Report' })).toBeVisible()
  await expect(page.getByText('Demo mode – not real AI evaluation')).toBeVisible()
  await expect(page.getByText('No account required.', { exact: false })).toBeVisible()
  await page.locator('details summary').first().click()
  await expect(page.getByText('Your answer', { exact: true }).first()).toBeVisible()
  await expect(page.getByRole('link', { name: 'Start your own interview' })).toHaveAttribute('href', '/interviews/new')
  expect(apiRequests).toEqual([])

  for (const width of [360, 768, 1280]) {
    await page.setViewportSize({ width, height: 900 })
    expect(await page.locator('body').evaluate(body => body.scrollWidth)).toBeLessThanOrEqual(width)
    expect((await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21aa']).analyze()).violations).toEqual([])
  }
  await page.evaluate(() => window.scrollTo(0, 0))
  await page.screenshot({ path: testInfo.outputPath('sample-report-1280.png'), animations: 'disabled' })
})
