import { useEffect, useState } from 'react'
import styles from './JobList.module.css'

type Job = {
  id: number
  received_at: string
  service: string
  alert_name: string
  severity: string
  status: 'pending' | 'running' | 'done' | 'failed'
}

async function fetchJobs(): Promise<Job[]> {
  const response = await fetch('/api/jobs')
  if (!response.ok) {
    throw new Error(`the server answered ${response.status}`)
  }
  const body = await response.json()
  return body.jobs
}

function JobRow({ job }: { job: Job }) {
  return (
    <tr>
      <td>{new Date(job.received_at).toLocaleString()}</td>
      <td>{job.service}</td>
      <td>{job.alert_name}</td>
      <td>{job.severity}</td>
      <td className={job.status === 'failed' ? styles.failed : undefined}>{job.status}</td>
    </tr>
  )
}

function JobList() {
  const [jobs, setJobs] = useState<Job[] | null>(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    fetchJobs()
      .then(setJobs)
      .catch(() => setFailed(true))
  }, [])

  if (failed) {
    return <p role="alert">Could not load the jobs.</p>
  }
  if (jobs === null) {
    return <p>Loading...</p>
  }
  if (jobs.length === 0) {
    return <p>No jobs yet.</p>
  }
  return (
    <table className={styles.table}>
      <thead>
        <tr>
          <th>Time</th>
          <th>Service</th>
          <th>Alert</th>
          <th>Severity</th>
          <th>Status</th>
        </tr>
      </thead>
      <tbody>
        {jobs.map((job) => (
          <JobRow key={job.id} job={job} />
        ))}
      </tbody>
    </table>
  )
}

export default JobList
