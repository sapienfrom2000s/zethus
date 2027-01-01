import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import type { JobDetails } from './api.ts'
import App from './App.tsx'

const HTML = '<img src="x" onerror="alert(1)">'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  window.history.pushState({}, '', '/')
})

function open(path: string, body: object, status = 200) {
  window.history.pushState({}, '', path)
  const fetch = vi.fn(async (url: string) => {
    if (url === '/api/me') {
      return Response.json({ email: 'asha@example.com' })
    }
    return Response.json(body, { status })
  })
  vi.stubGlobal('fetch', fetch)
  return { fetch, ...render(<App />) }
}

function job(changes: Partial<JobDetails>): JobDetails {
  return {
    id: 7,
    received_at: '2026-12-03T10:16:00+00:00',
    status: 'done',
    alert: {
      service: 'web-bff',
      alert_name: 'HighErrorRate',
      severity: 'critical',
      started_at: '2026-12-03T10:15:00+00:00',
      description: 'errors on 12% of requests',
    },
    reply: {
      hypothesis: 'Postgres is slow.',
      evidence: ['database query timeout'],
      confidence: 80,
      next_step: 'Check postgres.',
    },
    stop_reason: 'answered',
    messages: [],
    ...changes,
  }
}

test('shows the alert, the answer and every step in order', async () => {
  const messages = [
    { id: 0, turn: 1, role: 'system', text: 'You help.\nRules', tool_calls: [] },
    { id: 1, turn: 1, role: 'user', text: 'the prompt', tool_calls: [] },
    {
      id: 2,
      turn: 1,
      role: 'assistant',
      text: '',
      tool_calls: [{ name: 'query_logs', arguments: '{"service":"postgres"}' }],
    },
    { id: 3, turn: 1, role: 'tool', text: '{"service":"postgres","queries":[]}', tool_calls: [] },
    { id: 4, turn: 2, role: 'error', text: 'LLM call failed', tool_calls: [] },
  ]
  const { fetch, container } = open('/jobs/7', job({ messages }))

  await screen.findByRole('heading', { name: 'HighErrorRate' })
  expect(fetch).toHaveBeenCalledWith('/api/jobs/7')
  screen.getByText('errors on 12% of requests')
  screen.getByText('Postgres is slow.')
  screen.getByText('database query timeout')
  screen.getByText('80 / 100')
  screen.getByText('The LLM gave the final answer.')
  const steps = [...container.querySelectorAll('summary')].map((step) =>
    [...step.children].map((part) => part.textContent),
  )
  expect(steps).toEqual([
    ['System prompt', 'You help.', '2 lines'],
    ['Alert', 'Sent the alert, the notes and the logs to the LLM', '1 line'],
    ['LLM', 'Asked for the logs of postgres', '4 lines'],
    ['Tool', 'Gave the logs of postgres', '4 lines'],
    ['Error', 'LLM call failed', '1 line'],
  ])
  expect(container.querySelector('details[open]')).toBeNull()
  screen.getByText('the prompt')
})

test('shows the error of a failed job', async () => {
  const reply = { error: 'no final answer in 5 turns' }
  open('/jobs/7', job({ status: 'failed', reply, stop_reason: 'turn_limit' }))

  await screen.findByText('no final answer in 5 turns')
  screen.getByText(/used all its turns/)
})

test('works for a running job', async () => {
  open('/jobs/7', job({ status: 'running', reply: null, stop_reason: '' }))

  await screen.findByText('There is no result yet.')
  screen.getByText('running')
})

test('shows HTML inside a log line or an LLM reply as text', async () => {
  const messages = [
    { id: 1, turn: 1, role: 'tool', text: `log ${HTML}`, tool_calls: [] },
    { id: 2, turn: 2, role: 'assistant', text: `reply ${HTML}`, tool_calls: [] },
  ]
  const reply = { hypothesis: `cause ${HTML}`, evidence: [HTML], confidence: 1, next_step: HTML }
  const { container } = open('/jobs/7', job({ messages, reply }))

  await screen.findByText(`log ${HTML}`)
  expect(screen.getAllByText(`reply ${HTML}`)).toHaveLength(2)
  screen.getByText(`cause ${HTML}`)
  expect(container.querySelector('img')).toBeNull()
})

test('shows a 404 page for a job that does not exist', async () => {
  open('/jobs/99', { error: 'not found' }, 404)
  await screen.findByRole('heading', { name: '404: not found' })
})

test('shows a 404 page for an unknown path', async () => {
  open('/nothing', {})
  await screen.findByRole('heading', { name: '404: not found' })
})
