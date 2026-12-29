import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import App from './App.tsx'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

// A small server with one user. The correct password is "correct".
function startServer(signedIn: boolean) {
  vi.stubGlobal('fetch', async (url: string, options?: RequestInit) => {
    if (url === '/api/login') {
      const { password } = JSON.parse(String(options?.body))
      signedIn = password === 'correct'
      return Response.json({}, { status: signedIn ? 200 : 401 })
    }
    if (url === '/api/logout') {
      signedIn = false
      return Response.json({})
    }
    if (!signedIn) {
      return Response.json({}, { status: 401 })
    }
    return Response.json(url === '/api/me' ? { email: 'asha@example.com' } : { jobs: [] })
  })
}

async function signIn(password: string) {
  fireEvent.change(await screen.findByLabelText('Email'), { target: { value: 'asha@example.com' } })
  fireEvent.change(screen.getByLabelText('Password'), { target: { value: password } })
  fireEvent.click(screen.getByRole('button', { name: 'Sign in' }))
}

test('shows the jobs after sign in', async () => {
  startServer(false)
  render(<App />)
  await signIn('correct')

  await screen.findByText('No jobs yet.')
  screen.getByText('asha@example.com')
})

test('says when the password is wrong', async () => {
  startServer(false)
  render(<App />)
  await signIn('wrong')

  expect((await screen.findByRole('alert')).textContent).toBe('Wrong email or password.')
  expect(screen.queryByText('No jobs yet.')).toBeNull()
})

test('shows the sign in form after sign out', async () => {
  startServer(true)
  render(<App />)
  fireEvent.click(await screen.findByRole('button', { name: 'Sign out' }))

  await screen.findByLabelText('Password')
  expect(screen.queryByText('No jobs yet.')).toBeNull()
})
