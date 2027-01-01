import type { Message } from '../api.ts'
import { details, label, summary } from '../steps.ts'
import styles from './StepList.module.css'

function Step({ message, isAlert }: { message: Message; isAlert: boolean }) {
  const text = details(message)
  const lines = text.split('\n').length
  return (
    <li>
      <details className={styles.step}>
        <summary>
          <span className={styles.label} data-role={message.role}>
            {label(message, isAlert)}
          </span>
          <span className={styles.summary}>{summary(message, isAlert)}</span>
          <span className={styles.size}>{lines === 1 ? '1 line' : `${lines} lines`}</span>
        </summary>
        <pre>{text}</pre>
      </details>
    </li>
  )
}

function StepList({ messages }: { messages: Message[] }) {
  const alert = messages.find((message) => message.role === 'user')
  return (
    <section>
      <h2>How it was analysed</h2>
      {messages.length === 0 && <p>No steps yet.</p>}
      <ol className={styles.list}>
        {messages.map((message) => (
          <Step key={message.id} message={message} isAlert={message === alert} />
        ))}
      </ol>
    </section>
  )
}

export default StepList
