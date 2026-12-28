import { render, screen } from '@testing-library/react'
import { expect, test } from 'vitest'
import App from './App.tsx'

test('shows the name', () => {
  render(<App />)
  expect(screen.getByRole('banner').textContent).toBe('zethus')
})
