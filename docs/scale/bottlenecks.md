# Scale: known bottlenecks

## 100 requests hit the server at once

The server does not start 100 workers. It runs a few requests at a time.
The rest wait in the run-log table.

Why:

- 100 workers is not feasible. Each worker needs memory, and each run
  makes an LLM call that costs money.
- SQLite allows only one writer at a time. Many workers would wait for
  each other on every write, and the database would stay locked.

So the limit is the number of runs at the same time, not the number of
requests.

Revisit when waiting requests are not cleared fast enough. Fix then:
move the run-log table to Postgres.
