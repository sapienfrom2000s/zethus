# MVP — the first version

Small on purpose. One trigger, one environment, read-only agent.

## Scope

- **One trigger:** a PagerDuty or Alertmanager webhook, for one environment.
- **Read-only:** the agent cannot change anything. Its only output is one
  reply in the server log.
- **Result:** one reply per alert in the server log — summary, top hypothesis with
  evidence, confidence, and a suggested next step for the on-call
  person.

Not in the MVP: sub-agents, orchestrator, vector search, Neo4j,
auto-built dependency graph, multi-cluster. Also no cross-service incident
matching — `find_incidents(service)` over a few JSON files is enough. And no
separate triage stage: the LLM does it as part of the investigation (if the
data shows known noise, the output says so and stops).

## Build (in this order)

1. **Webhook receiver** — turn the incoming alert into a service name plus a
   fixed set of fields (severity, start time, description). Then: dedup
   check → insert one pending row in the `jobs` table → answer 202
   immediately. The handler never investigates (decision 0002). The
   investigation starts as a background task in the same process and runs
   the steps below. One investigation at a time.
2. **CI** — from the first real code on: `just lint`, `just typecheck`
   (mypy), `just test`, data-file validation on every PR. Cheap, and it
   protects every step after it. The eval job is added later, when fixtures
   exist.
3. **Context fetch** — read the service's context file, the last 6 hours of
   change events from the local DB, and its direct dependencies from a
   hand-written `graph.json`. All local, all in parallel.
4. **Live queries** — run the fixed PromQL/LogQL queries for that service in
   parallel, with capped output.
5. **The agent loop** — the first LLM call gets everything above. The LLM can
   then ask for the notes or the logs of another service. It ends with the
   fixed JSON: hypothesis, evidence, confidence, next_step. At most 10 LLM
   calls per job (decision 0007).
6. **Reply in the server log.**
7. **Database tables** — two tables in one SQLite file:
   - `jobs`: one row per job, with the alert, the status, the reply and why
     the run stopped. A pending row is work waiting to run.
   - `messages`: one row per message, with the prompt, every LLM reply and
     every tool result.

8. **List page** — a page in the browser that shows all jobs, newest first.
   It only reads the `jobs` table.
9. **Job page** — a page for one job: the alert, the final answer or the
   error, why the run stopped, and every message in order.

## Data to prepare

- Hand-write `graph.json` and context files for your 5-10 noisiest services.
- One event ingester only: ArgoCD or GitHub Actions webhook.
- Write 10-20 past incidents as JSON. These are also the first eval set
  (see testing.md).

## Decisions that apply here

- [0001-python.md](decisions/0001-python.md): the implementation language is
  Python.
- [0002-receiver-worker-split.md](decisions/0002-receiver-worker-split.md):
  the receiver and the investigation run in one process.
- [0006-reply-to-server-log.md](decisions/0006-reply-to-server-log.md):
  the reply goes to the server log, not to Slack, for now.
- [0007-agent-loop.md](decisions/0007-agent-loop.md):
  the LLM can ask for more data, for at most 10 turns.
- [0009-react.md](decisions/0009-react.md): the front end uses React.
