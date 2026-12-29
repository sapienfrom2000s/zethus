type Status = 'pending' | 'running' | 'done' | 'failed'

export type Job = {
  id: number
  received_at: string
  service: string
  alert_name: string
  severity: string
  status: Status
}

export type Answer = {
  hypothesis: string
  evidence: string[]
  confidence: number
  next_step: string
}

export type ToolCall = {
  name: string
  arguments: string
}

export type Message = {
  id: number
  turn: number
  role: string
  text: string
  tool_calls: ToolCall[]
}

export type JobDetails = {
  id: number
  received_at: string
  status: Status
  alert: {
    service: string
    alert_name: string
    severity: string
    started_at: string
    description: string
  }
  reply: Answer | { error: string } | null
  stop_reason: string
  messages: Message[]
}

export async function fetchJobs(): Promise<Job[]> {
  const response = await fetch('/api/jobs')
  if (!response.ok) {
    throw new Error(`the server answered ${response.status}`)
  }
  const body = await response.json()
  return body.jobs
}

// Gives null when there is no job with this id.
export async function fetchJob(id: string): Promise<JobDetails | null> {
  const response = await fetch(`/api/jobs/${id}`)
  if (response.status === 404) {
    return null
  }
  if (!response.ok) {
    throw new Error(`the server answered ${response.status}`)
  }
  return response.json()
}
