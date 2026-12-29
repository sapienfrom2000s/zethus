import { expect, test } from '@playwright/test'

test.beforeEach(async ({ page }) => {
  await page.route('/api/me', (route) => route.fulfill({ json: { email: 'asha@example.com' } }))
})

test('the page shows the jobs, and does not run HTML inside an alert', async ({ page }) => {
  const html = '<img src="x" onerror="document.title = \'hacked\'">'
  const job = {
    id: 1,
    received_at: '2026-12-03T10:16:00+00:00',
    service: 'web-bff',
    alert_name: html,
    severity: 'critical',
    status: 'done',
  }
  await page.route('/api/jobs', (route) => route.fulfill({ json: { jobs: [job] } }))

  await page.goto('/')
  await expect(page.getByRole('banner')).toContainText('zethus')
  await expect(page.getByRole('cell', { name: html })).toBeVisible()
  await expect(page.locator('img')).toHaveCount(0)
  await expect(page).toHaveTitle('zethus')
})

test('a click anywhere on a row opens the job page', async ({ page }) => {
  const alert = {
    service: 'web-bff',
    alert_name: 'HighErrorRate',
    severity: 'critical',
    started_at: '2026-12-03T10:15:00+00:00',
    description: 'errors',
  }
  const common = { id: 7, received_at: '2026-12-03T10:16:00+00:00', status: 'running' }
  await page.route('/api/jobs', (route) =>
    route.fulfill({ json: { jobs: [{ ...common, ...alert }] } }),
  )
  await page.route('/api/jobs/7', (route) =>
    route.fulfill({ json: { ...common, alert, reply: null, stop_reason: '', messages: [] } }),
  )

  await page.goto('/')
  const status = await page.getByRole('cell', { name: 'running' }).boundingBox()
  await page.mouse.click(status!.x + 5, status!.y + 5)
  await expect(page).toHaveURL('/jobs/7')
  await expect(page.getByRole('heading', { name: 'HighErrorRate' })).toBeVisible()
})
