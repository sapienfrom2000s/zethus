# Decision: the receiver and the investigation run in one process

Date: 2026-12-03
Status: decided

## Approaches

Both approaches handle the webhook the same way: dedup check → insert
one pending row in the run-log table → answer 202. In both, the
run-log table is the queue. No Redis, no Celery.

They differ in where the investigation runs:

1. **Two processes.** A receiver runs the HTTP server. A worker is a
   separate loop that picks the oldest pending row and investigates it,
   one at a time.
2. **One process with an event loop.** The event loop is the part of
   Python that runs many tasks in one process: when a task waits, it
   lets other tasks run. The investigation starts as a background task
   in the same process as the webhook handler.

## Choice

Approach 2, because it has fewer moving parts: one process to run, one
entry point, and no worker loop.

## Why the investigation must not block the webhook

An investigation takes up to a few minutes. The webhook must answer in
under a second. If the investigation blocks the process, the sender
times out and retries, which gives duplicate runs.

So every call inside an investigation must be `async` (HTTP, LLM, Slack,
database).

## Revisit when

The webhook does not answer in under a second during an investigation.
Then move to approach 1.
