import { useEffect, useState } from 'react'
import { fetchJob, type JobDetails } from '../api.ts'
import styles from './JobPage.module.css'
import NotFound from './NotFound.tsx'
import Result from './Result.tsx'
import StepList from './StepList.tsx'

function AlertCard({ job }: { job: JobDetails }) {
  return (
    <section className={styles.card}>
      <div className={styles.cardTitle}>
        <h2>Alert</h2>
      </div>
      <dl className={styles.fields}>
        <dt>Service</dt>
        <dd>{job.alert.service}</dd>
        <dt>Severity</dt>
        <dd>{job.alert.severity}</dd>
        <dt>Started</dt>
        <dd>{new Date(job.alert.started_at).toLocaleString()}</dd>
        <dt>Received</dt>
        <dd>{new Date(job.received_at).toLocaleString()}</dd>
        <dt>Description</dt>
        <dd>{job.alert.description}</dd>
      </dl>
    </section>
  )
}

function JobPage({ id }: { id: string }) {
  const [job, setJob] = useState<JobDetails | null>(null)
  const [problem, setProblem] = useState<'not found' | 'failed' | null>(null)

  useEffect(() => {
    fetchJob(id)
      .then((found) => (found ? setJob(found) : setProblem('not found')))
      .catch(() => setProblem('failed'))
  }, [id])

  if (problem === 'not found') {
    return <NotFound />
  }
  if (problem === 'failed') {
    return <p role="alert">Could not load the job.</p>
  }
  if (job === null) {
    return <p>Loading...</p>
  }
  return (
    <div className={styles.page}>
      <a href="/">All jobs</a>
      <h1>{job.alert.alert_name}</h1>
      <div className={styles.cards}>
        <AlertCard job={job} />
        <Result job={job} />
      </div>
      <StepList messages={job.messages} />
    </div>
  )
}

export default JobPage
