# Scale: known bottlenecks

Limits we accept on purpose, or handle cheaply on purpose. Each one says
when to revisit it.

## One investigation at a time

The MVP worker is a single loop: it picks the oldest pending row from
the run-log table, investigates, posts to Slack, then takes the next
one. While it works on one alert, a second alert waits as a pending
row.

Note the difference:

- **Inside one run:** context fetch and live queries run in parallel.
- **Across runs:** one at a time. This is the accepted limit.

Why it is fine now: the load is a few alerts per hour, and one run takes
seconds to a minute. Nothing is lost — a waiting alert sits in the table.

Revisit when alerts pile up faster than one worker clears them. The fix
is small: more worker processes, each claiming a row atomically. See
docs/decisions/0002-receiver-worker-split.md.

## The webhook answers instantly, the work is queued

The receiver and the worker are two processes (decision 0002). The
receiver only does a dedup check and inserts a pending row, so the
sender (Alertmanager or PagerDuty) gets its answer in under a second.
The slow part — queries, LLM call, Slack post — happens in the worker.

This split exists from day one. Without it, a slow investigation makes
the sender time out and retry, which creates duplicate runs.

## SQLite: one writer at a time

SQLite locks the whole file on writes. Writes here are short, so a few
workers on one machine are fine.

Revisit when: many workers, or writes start to queue up. Fix then:
batch writes, or move the hot tables to Postgres.

## The real limit is the LLM budget, not the queue

Each investigation makes one or two LLM calls that take tens of seconds
and cost money. At any size, worker count should follow the LLM budget,
not the alert rate. If 200 alerts fire in one bad hour, the correct
answer is dedup and grouping, not 200 parallel LLM runs.
