import type { Message } from '../api.ts'
import { details, label, summary } from '../steps.ts'
import styles from './StepList.module.css'

function Step({ message, isFirst }: { message: Message; isFirst: boolean }) {
  const text = details(message)
  const lines = text.split('\n').length
  return (
    <li>
      <details className={styles.step}>
        <summary>
          <span className={styles.label} data-role={message.role}>
            {label(message, isFirst)}
          </span>
          <span className={styles.summary}>{summary(message, isFirst)}</span>
          <span className={styles.size}>{lines === 1 ? '1 line' : `${lines} lines`}</span>
        </summary>
        <pre>{text}</pre>
      </details>
    </li>
  )
}

function StepList({ messages }: { messages: Message[] }) {
  return (
    <section>
      <h2>How it was analysed</h2>
      {messages.length === 0 && <p>No steps yet.</p>}
      <ol className={styles.list}>
        {messages.map((message, index) => (
          <Step key={message.id} message={message} isFirst={index === 0} />
        ))}
      </ol>
    </section>
  )
}

export default StepList
