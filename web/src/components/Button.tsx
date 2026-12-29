import type { ReactNode } from 'react'
import styles from './Button.module.css'

function Button({ children, onClick }: { children: ReactNode; onClick?: () => void }) {
  return (
    <button className={styles.button} onClick={onClick}>
      {children}
    </button>
  )
}

export default Button
