import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import App from './App.tsx'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

function job(id: number, status: string, alertName = 'HighErrorRate') {
  return {
    id,
    received_at: '2026-12-03T10:16:00+00:00',
    service: 'web-bff',
    alert_name: alertName,
    severity: 'critical',
    status,
  }
}

function serverAnswers(body: object, status = 200) {
  vi.stubGlobal('fetch', async (url: string) => {
    if (url === '/api/me') {
      return Response.json({ email: 'asha@example.com' })
    }
    return Response.json(body, { status })
  })
}

test('shows the name', async () => {
  serverAnswers({ jobs: [] })
  render(<App />)
  screen.getByText('zethus')
  await screen.findByText('No jobs yet.')
})

test('shows jobs of every status, in the order the server gives', async () => {
  serverAnswers({
    jobs: [job(4, 'pending'), job(3, 'running'), job(2, 'done'), job(1, 'failed')],
  })
  render(<App />)
  await screen.findByRole('table')

  const rows = screen.getAllByRole('row').slice(1)
  const statuses = rows.map((row) => row.lastElementChild?.textContent)
  expect(statuses).toEqual(['pending', 'running', 'done', 'failed'])
  expect(rows[0].textContent).toContain('web-bff')
  expect(rows[0].textContent).toContain('HighErrorRate')
  expect(rows[0].textContent).toContain('critical')
})

test('shows HTML inside an alert as text', async () => {
  const html = '<img src="x" onerror="alert(1)">'
  serverAnswers({ jobs: [job(1, 'done', html)] })
  const { container } = render(<App />)

  await screen.findByText(html)
  expect(container.querySelector('img')).toBeNull()
})

test('says when the jobs could not be loaded', async () => {
  serverAnswers({ error: 'broken' }, 500)
  render(<App />)
  expect((await screen.findByRole('alert')).textContent).toBe('Could not load the jobs.')
})
