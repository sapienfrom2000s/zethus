import type { Answer, JobDetails } from '../api.ts'
import styles from './JobPage.module.css'

const STOP_REASONS: Record<string, string> = {
  answered: 'The LLM gave the final answer.',
  turn_limit: 'The LLM used all its turns and gave no final answer.',
  error: 'There was an error.',
}

function AnswerFields({ answer }: { answer: Answer }) {
  return (
    <>
      <dt>Hypothesis</dt>
      <dd>{answer.hypothesis}</dd>
      <dt>Evidence</dt>
      <dd>
        <ul>
          {answer.evidence.map((item, index) => (
            <li key={index}>{item}</li>
          ))}
        </ul>
      </dd>
      <dt>Confidence</dt>
      <dd>{answer.confidence} / 100</dd>
      <dt>Next step</dt>
      <dd>{answer.next_step}</dd>
    </>
  )
}

function ErrorFields({ error }: { error: string }) {
  return (
    <>
      <dt>Error</dt>
      <dd className={styles.failed}>{error}</dd>
    </>
  )
}

function ResultFields({ job }: { job: JobDetails }) {
  if (job.reply === null) {
    return <p className={styles.fields}>There is no result yet.</p>
  }
  return (
    <dl className={styles.fields}>
      {'error' in job.reply ? (
        <ErrorFields error={job.reply.error} />
      ) : (
        <AnswerFields answer={job.reply} />
      )}
      <dt>Why the run stopped</dt>
      <dd>{STOP_REASONS[job.stop_reason] ?? 'Not known'}</dd>
    </dl>
  )
}

function Result({ job }: { job: JobDetails }) {
  return (
    <section className={styles.card}>
      <div className={styles.cardTitle}>
        <h2>Result</h2>
        <span className={job.status === 'failed' ? styles.failed : undefined}>{job.status}</span>
      </div>
      <ResultFields job={job} />
    </section>
  )
}

export default Result
