# Decision: the LLM picks the time window of a log query

Date: 2026-12-28
Status: decided

## Approaches

1. **Fixed window.** The tool `query_logs` always reads the last 6 hours.
2. **Start and end time.** The LLM sends both as exact times.
3. **Minutes around the alert.** The LLM sends how many minutes before and
   after the start of the alert.

## Choice

Approach 2.

The first query, which runs before the first LLM call, stays at the last 6
hours. One query still returns at most 50 lines, the newest first.

## Why

- With a fixed window, asking again for the same service gives the same lines.
- The LLM can look at the time when the problem started. To see older lines,
  it asks again with an earlier end.
- Exact times are easy for the LLM, because the alert and every log line have
  one.
