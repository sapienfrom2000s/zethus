import type { Message, ToolCall } from './api.ts'

const LABELS: Record<string, string> = {
  system: 'System prompt',
  user: 'Zethus',
  assistant: 'LLM',
  tool: 'Tool',
  error: 'Error',
}

export function label(message: Message, isAlert: boolean): string {
  if (isAlert) {
    return 'Alert'
  }
  return LABELS[message.role] ?? message.role
}

// One line that says what happened in this step.
export function summary(message: Message, isAlert: boolean): string {
  if (isAlert) {
    return 'Sent the alert, the notes and the logs to the LLM'
  }
  if (message.tool_calls.length > 0) {
    return message.tool_calls.map(describeCall).join(', ')
  }
  if (message.role === 'tool') {
    return describeResult(message.text)
  }
  return message.text.split('\n')[0]
}

function describeCall(call: ToolCall): string {
  const service = readObject(call.arguments).service
  if (call.name === 'submit_analysis') {
    return 'Gave an answer'
  }
  if (call.name === 'query_logs') {
    return `Asked for the logs of ${service}`
  }
  if (call.name === 'get_service_context') {
    return `Asked for the notes of ${service}`
  }
  return `Called ${call.name}`
}

function describeResult(text: string): string {
  const result = readObject(text)
  if (result.error) {
    return `Error: ${result.error}`
  }
  if (result.queries) {
    return `Gave the logs of ${result.service}`
  }
  if (result.service) {
    return `Gave the notes of ${result.service}`
  }
  return 'Gave a result'
}

// Gives an empty object when the text is not a JSON object.
function readObject(text: string): Record<string, unknown> {
  try {
    return Object(JSON.parse(text))
  } catch {
    return {}
  }
}

// The full text of the step.
export function details(message: Message): string {
  const parts = []
  if (message.text) {
    parts.push(format(message.text))
  }
  for (const call of message.tool_calls) {
    parts.push(`${call.name}\n${format(call.arguments)}`)
  }
  return parts.join('\n\n')
}

// Puts JSON on many lines. Other text stays as it is.
function format(text: string): string {
  try {
    return JSON.stringify(JSON.parse(text), null, 2)
  } catch {
    return text
  }
}
