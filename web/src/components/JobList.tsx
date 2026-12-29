import { useEffect, useState } from 'react'
import { fetchJobs, type Job } from '../api.ts'
import styles from './JobList.module.css'

function JobRow({ job }: { job: Job }) {
  return (
    <tr>
      <td>{new Date(job.received_at).toLocaleString()}</td>
      <td>{job.service}</td>
      <td>
        <a href={`/jobs/${job.id}`}>{job.alert_name}</a>
      </td>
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
