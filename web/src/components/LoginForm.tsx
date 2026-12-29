import { useState, type FormEvent } from 'react'
import { login } from '../api.ts'
import Button from './Button.tsx'
import styles from './LoginForm.module.css'

function LoginForm({ onSignIn }: { onSignIn: () => void }) {
  const [problem, setProblem] = useState('')

  function signIn(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    setProblem('')
    login(String(form.get('email')), String(form.get('password')))
      .then((correct) => (correct ? onSignIn() : setProblem('Wrong email or password.')))
      .catch(() => setProblem('Could not sign in. Try again.'))
  }

  return (
    <form className={styles.form} onSubmit={signIn}>
      <h1>Sign in</h1>
      <label>
        Email
        <input name="email" type="email" autoComplete="username" required />
      </label>
      <label>
        Password
        <input name="password" type="password" autoComplete="current-password" required />
      </label>
      {problem && <p role="alert">{problem}</p>}
      <Button>Sign in</Button>
    </form>
  )
}

export default LoginForm
