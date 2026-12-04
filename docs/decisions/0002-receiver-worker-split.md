# Decision: the receiver and the investigation run in one process

Date: 2026-12-03
Status: decided

## Approaches

### 1. Two processes

The receiver and the worker are two separate processes.

- **Receiver** (runs the HTTP server): dedup check → insert one pending
  row in the run-log table → answer 202.
- **Worker** (a loop): pick the oldest pending row, investigate, post to
  Slack, update the row. One investigation at a time.
- The run-log table is the queue between them.

Entry points: `make run-receiver` and `make run-worker`.

### 2. One process with an event loop

The event loop is the part of Python that runs many tasks in one
process: when a task waits, it lets other tasks run.

1. The webhook comes in.
2. The handler does a dedup check, inserts one pending row in the
   run-log table, and answers 202.
3. The investigation starts as a background task in the same process.

The run-log table is still the queue. No Redis, no Celery.

## Choice

Approach 2, because it has fewer moving parts.

| | Two processes | One process, event loop |
|---|---|---|
| Parts to run | 2 | 1 |
| Entry points | 2 | 1 |
| Handoff code | Worker loop that picks pending rows | One task per new row |

## Why not one process without an event loop

The webhook must answer in under a second. An investigation takes up to
a few minutes. If the investigation blocks the process, the sender times
out and retries, which gives duplicate runs.

## Rule

Every call inside an investigation must be `async` (HTTP, LLM, Slack,
database). One blocking call stops the webhook from answering.

## Revisit when

The webhook does not answer in under a second during an investigation.
Then move to approach 1: a receiver and a worker.
