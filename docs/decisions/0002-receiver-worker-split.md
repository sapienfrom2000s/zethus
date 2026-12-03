# Decision: receiver and worker are two processes

Date: 2026-12-03
Status: decided

## Choice

The webhook receiver and the investigation worker run as two separate
processes, from day one. Same code, same table.

- **Receiver** (runs the HTTP server): dedup check → insert one pending
  row in the run-log table → answer 202 immediately.
- **Worker** (a loop): pick the oldest pending row, investigate, post to
  Slack, update the row. One investigation at a time.
- The run-log table (MVP-6) doubles as the queue. No Redis, no Celery,
  no extra moving part.

Entry points: `make run-receiver` and `make run-worker`.

## Why

- The webhook must answer in under a second, always. An investigation
  can take minutes. One process means the sender (Alertmanager or
  PagerDuty) times out, marks the delivery failed, and retries —
  duplicate runs.
- Two processes cost almost nothing: two entry points, one shared
  table.
- A slow or crashing worker never blocks incoming alerts. They just wait
  as pending rows.

## Revisit when

- Alerts pile up faster than one worker clears them: run more worker
  processes. Each claims a row atomically
  (`UPDATE ... SET status = 'running' WHERE id = <oldest pending>`), so
  no two workers take the same alert.
- The table is the strain point: move the queue to a real one (Redis,
  SQS, or Postgres `SKIP LOCKED`). The receiver and the worker code stay
  the same size; only the queue's storage changes.
- The real limit at any size is the LLM call budget, not the queue.
  Worker count should follow the LLM budget, not the alert rate.
