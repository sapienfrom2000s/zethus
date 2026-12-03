# Scale: known bottlenecks

Limits we accept on purpose. Each one says when to revisit it.

## The webhook receiver handles one request at a time

The MVP server is a plain, single-threaded process. While it works on one
alert (fetch, queries, LLM call, Slack post), a second alert that arrives
waits until the first one is done.

Note the difference:

- **Inside one run:** context fetch and live queries run in parallel.
  This stays.
- **Across runs:** one run at a time. This is the accepted limit.

Why it is fine for now: the load is a few alerts per hour, and one run
takes seconds to a minute. A queue solves a problem we do not have yet.

Revisit when:

- alerts per hour grow enough that a second alert waits more than a few
  minutes, or
- a slow LLM call starts to stack up waiting alerts.

The fix then is small: a queue with one worker (still one run at a time,
but the webhook answers instantly), and more workers only after that is
not enough.
