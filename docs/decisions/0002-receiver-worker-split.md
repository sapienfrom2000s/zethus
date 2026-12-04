# Decision: receiver and worker are two processes

Date: 2026-12-03
Status: decided

## Choice

- **Receiver:** dedup check → insert one pending row in the run-log
  table → answer 202.
- **Worker:** pick the oldest pending row, investigate, post to Slack,
  update the row.
- The run-log table is the queue. No Redis, no Celery.

Entry points: `make run-receiver` and `make run-worker`.

## Why

The webhook must answer in under a second. An investigation takes up to
a few minutes. In one process the sender times out and retries, which
gives duplicate runs.

## Revisit when

Waiting alerts are not cleared fast enough. See docs/scale/bottlenecks.md.
