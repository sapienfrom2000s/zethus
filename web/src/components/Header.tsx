import { useState } from 'react'
import { logout } from '../api.ts'
import Button from './Button.tsx'
import styles from './Header.module.css'

function Header({ email, onSignOut }: { email: string | null; onSignOut: () => void }) {
  const [failed, setFailed] = useState(false)

  function signOut() {
    setFailed(false)
    logout()
      .then(onSignOut)
      .catch(() => setFailed(true))
  }

  return (
    <header className={styles.header}>
      <span className={styles.name}>zethus</span>
      {email && (
        <div className={styles.user}>
          {failed && <span role="alert">Could not sign out.</span>}
          <span>{email}</span>
          <Button onClick={signOut}>Sign out</Button>
        </div>
      )}
    </header>
  )
}

export default Header
