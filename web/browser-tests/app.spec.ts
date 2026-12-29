import { expect, test } from '@playwright/test'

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
  await expect(page.getByRole('banner')).toHaveText('zethus')
  await expect(page.getByRole('cell', { name: html })).toBeVisible()
  await expect(page.locator('img')).toHaveCount(0)
  await expect(page).toHaveTitle('zethus')
})
