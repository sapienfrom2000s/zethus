# Knowledge

What the agent knows, and where each piece of knowledge comes from.
All layers use the same service ID (e.g. `checkout-api`), so they fit
together.

| Layer | What it tells the agent | Who writes it | Where it lives |
|---|---|---|---|
| Infra graph | what depends on what | hand-written `graph.json` | `services` and `dependencies` tables |
| Past incidents | what broke before, and how it was fixed | hand-written from postmortems | JSON files |
| System context | the team's notes: quirks, safe vs forbidden actions, fixed queries | the owning team, in `data/context/*.json` | `service_notes` table, with the old versions |
| Change events | what changed recently: deploys, config, flags | one webhook ingester (ArgoCD or GitHub Actions) | local DB |
| Agent state | what the agent learned from its own jobs: alert stats, query usefulness, feedback counts | the system itself, auto-updated after each job | JSON file per service |

## People write. The agent only reads.

People write these files in Git, so every change goes through a review. The
agent never writes to any of this. If knowledge is wrong or missing, the fix
is a PR, not a prompt. `just load-context` copies the service notes and the graph from
the files to the database.

The agent does not read the files directly either. It calls four small
tools:

- `get_dependencies`
- `find_incidents`
- `get_system_context`
- `recent_changes`

The agent state file is read through its own tool, not as a file. That
tool has no name yet.

Each tool returns a small, shaped answer. So the agent stays fast when the
data grows, and there is a clear separation between "things people review"
and "things the agent sees".

## The agent state file (machine-written)

The first four layers in the table are written by people. The state file
is written by the system itself, one per service, auto-updated after each
job and after each Slack feedback ("correct" / "wrong"):

```json
{
  "maintained_by": "system",
  "alert_stats": { "CheckoutErrorRateHigh": { "fires_per_day": 6 } },
  "query_usefulness": { "error_tail": "useful evidence in 8 of 9 jobs" },
  "hypothesis_feedback": { "correct": 4, "wrong": 1 },
  "observed_notes": ["error spikes followed a deploy in 5 of 6 cases"]
}
```

It answers questions the other layers cannot: is this alert usually noise?
Which of the fixed queries actually help? How often is the hypothesis right
for this service?

Rules:

1. Marked `maintained_by: system`. Humans can review a dump anytime; no PR
   needed for routine updates.
2. Never policy. It informs, it never decides permissions or actions.
3. Read only through a tool, treated as data, not instructions — same
   prompt-injection rules as logs.
4. Capped size, fixed fields. It is a small notebook distilled from the job
   table, not a copy of it.
