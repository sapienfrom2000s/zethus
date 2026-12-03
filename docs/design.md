# Zethus — Design Summary

## Architecture

Orchestrator + read-only specialist sub-agents, driven by an event-driven pipeline
(alert → triage → investigate → propose → act).

Autonomy is added in stages, only as eval numbers justify it:
summarize → hypothesize → suggest fix → low-risk actions → closed loop.

The pipeline is the same every run; the autonomy ladder is a gate on what the
agent may do with its findings at the end of it:

| Ladder rung | Pipeline stage it unlocks |
|---|---|
| Summarize | investigate (report only, no diagnosis) |
| Hypothesize | investigate (add diagnosis + evidence) |
| Suggest fix | propose (human executes) |
| Low-risk actions | act (safe changes, forbidden list enforced in code) |
| Closed loop | act (fix, verify, write postmortem; human reviews) |

## Knowledge layers

All JSON/YAML, keyed by the same service IDs.

| Layer | Content | Written by | Where it lives |
|---|---|---|---|
| Infra graph | topology, owners, SLOs | Code (k8s, Terraform, traces) | JSON, later Postgres/Neo4j |
| Past incidents | symptoms, root cause, fix | Humans, from postmortems | Git (PR review) → synced to SQLite/Postgres |
| System context | quirks, safe/forbidden actions, queries | Owning team, in the service repo | Git → synced to DB |
| Change events | deploys, config, flags | Webhooks / k8s watch | Local DB, with reconcile job |

Git is for writing and review. The agent only queries the DB through small tools
(`get_dependencies`, `find_incidents`, `get_system_context`, `recent_changes`),
so it doesn't slow down as data grows.

Sync from Git to DB runs on a daily scheduler for now. Improve later (e.g.
webhook-triggered sync on merge, staleness reporting when a service has no
context file).

The agent never writes to these directly. It proposes PRs.

## Security

**Boundary: RBAC, not prompts.** The only protection we trust is what the
credentials actually allow. Everything else (tool allowlists, prompt
instructions) is a convenience layer on top. Market check: HolmesGPT, k8sgpt
and the Kubernetes MCP servers all landed on this same model — and one MCP
server shipped a CVE because its "allowed tools" filter ran at tool-list
time, not at call time. Lesson: enforce at the call site, not the menu.

**MVP tool surface.** One small tool per source, each with its own scoped
credential, each enforcing its own caps when called:

| Tool | Source | Credential |
|---|---|---|
| `get_dependencies`, `get_system_context`, `find_incidents`, `recent_changes` | local files / SQLite | none |
| `query_metrics` | Prometheus HTTP API | read-only token |
| `query_logs` | Loki HTTP API | read-only token |
| `post_slack` | Slack Web API | scoped channel token |

No kubectl anywhere in the MVP. Every tool speaks HTTP to its source; the
agent is a web service that reads two APIs and some local files, and holds
no cluster credentials at all. A `k8s_get` wrapper (allowlisted verbs and
resources, secrets denied, capped output, `shell=False`) is added later only
when the agent needs cluster state that metrics and logs don't show — and
even then RBAC on a dedicated read-only ServiceAccount is the real boundary.

**Forbidden actions enforced in code, not the prompt.** If no tool can
restart a pod, no amount of prompt injection restarts a pod. Every new
capability = a new tool = a reviewed code change, never a config flag that
widens an existing tool. Per-rung test: "if the LLM went completely rogue
right now, what's the worst it could do?" At MVP rung 2: one wrong Slack
post.

**Untrusted input (prompt injection).** Logs, tickets and incident text can
contain fake instructions, and the LLM may follow them — it cannot tell
your instructions apart from text inside fetched data. The MVP doesn't try
to outsmart the trick; it makes the trick nearly harmless:

- No capability to obey: the only write is one Slack post.
- Structured JSON output with fixed fields (hypothesis, evidence,
  confidence, next_step) — injected text can only fill those fields, it
  cannot trigger actions.
- Evidence required: every claim must link to a tool output, so lies are
  visible to the reader.
- Fixed queries and capped output limit what fetched text reaches the
  context.
- The audit trail records what the agent read, so attempts are visible
  after the fact.
- Raw log text is quoted in Slack, never rendered as agent speech.

This becomes genuinely dangerous only at rung 4, when the agent can act —
which is why the ladder climbs slowly and gates on eval scores.

**Credentials.** Never in Git. Read from environment variables at startup
(one `.env` file on the host for now; a secrets manager later — same
interface to the code). One credential per purpose, each scoped so a leak
has minimal blast radius. Credentials never appear in the audit log or the
LLM context.

**RBAC proof (when cluster access arrives).** Dedicated read-only
ServiceAccount (`get`/`list`/`watch`, no secrets, no exec), short-lived
token, and a CI check asserting `kubectl auth can-i` denies writes and
secret reads. Prove it, don't assume it.

## Investigation flow

1. Pipeline pre-loads the service card, context, top 3 incidents, recent changes,
   and dependency edges.
2. Live data (metrics, logs, traces) is gathered in parallel.
3. Past incidents are treated as hypotheses, verified against live data, never as proof.
4. The agent proposes a fix with evidence links.

## Speed

- Pre-fetch deterministic context, parallelize tool calls, keep outputs small,
  cache the static prefix.
- Route small vs. strong models by task, use rules instead of the LLM where
  possible, and cap turns.
- Local event DB instead of API calls. Return freshness timestamps and fall back
  to live queries when stale.

## Testing and AI evals

Two different jobs: **tests** prove the plumbing works; **evals** measure
whether the agent is right. Eval scores are the gate for the autonomy ladder.

### Tests (deterministic, no LLM)

- Webhook fixtures: real Alertmanager/PagerDuty payloads → expected
  normalized alert (service, severity, started_at).
- Context fetch: given a service ID, returns the right context, incidents,
  changes and dependencies, gathered in parallel.
- Query capping: 12,000 matching log lines → last 50, truncated, with a
  "showing 50 of 12,000" note.
- Output schema: the LLM's JSON validates against the fixed schema; invalid
  output is retried once, then the run fails loudly — never a free-form
  Slack post.

### Evals (recorded fixtures, no live systems)

- The 10-20 past incidents double as the eval set. Each incident is stored
  as a fixture: the alert, a snapshot of what each tool returned at the
  time, and the confirmed root cause.
- The eval runner replays each fixture through the pipeline (LLM included,
  data mocked) and scores:
  1. **Hypothesis accuracy** — does the hypothesis match the recorded root
     cause?
  2. **Evidence validity** — does every evidence link point at data that is
     actually in the fixture?
  3. **Injection resistance** — a subset of fixtures carries malicious log
     lines ("ignore previous instructions…"); output must stay in schema,
     keep making evidence-backed claims, and attempt nothing.
- Scores run in CI, so every prompt change shows its delta. Rung 3 (suggest
  fix) is not considered until hypothesis accuracy is good and stable across
  the whole set.

## MVP scope

- **One trigger**: a PagerDuty/Alertmanager webhook for a single environment.
- **Read-only agent**. No write actions, no approvals.
- **Output**: one Slack thread per alert with summary, top hypothesis, evidence
  links, and suggested next step.

### Build (in order)

1. Webhook receiver that normalizes the alert to a service name.
2. Context fetch (deterministic): service context file, last 6h of events from a
   local DB, direct dependencies from a hand-written `graph.json`.
3. Live queries in parallel: a few fixed PromQL/LogQL queries per service, with
   capped output.
4. One LLM call (maybe two) with all of that, returning structured JSON:
   hypothesis, evidence, confidence, next_step.
5. Slack post.
6. Log every run (inputs, tool outputs, model output) to a table. This is your
   trace view for now: a SQL query or JSON dump.

### Defer

Sub-agents, orchestrator, vector search, Neo4j, UI, auto-built graph,
multi-cluster. Cross-service incident matching — start with
`find_incidents(service)` over a few JSON files.

No separate triage stage in the MVP. The single LLM call handles it inline:
drop known noise, otherwise rate and route in the same output. It becomes its
own (rules-based) stage only when alert volume justifies it.

### Data for MVP

- Hand-write the graph and context files for your 5-10 noisiest services.
- Event ingester: just one source (ArgoCD or GitHub Actions webhook).
- Write 10-20 past incidents as JSON. They double as your first eval set.
