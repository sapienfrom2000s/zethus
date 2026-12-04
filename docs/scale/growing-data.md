# Scale: what happens when the data grows

One rule for everything below: the agent only calls small tools, and every
tool returns a small answer. So when data grows, only the tool's inside
changes. The agent's input stays the same size.

## Finding incidents: today

One simple query: incidents for the alerting service, most recent 3. That is
all.

## Finding incidents: at scale

The problem at scale is not the database. It is picking the right 3.

When the eval set shows the agent got the wrong incidents, make the tool
smarter — first better text matching, later vector search (vectors match by
meaning, so different words still match; it needs Postgres with the
`pgvector` add-on, see [bottlenecks.md](bottlenecks.md)).

The tool's input and output never change. Only its inside.

## What each incident record carries

```json
{
  "symptoms": "error rate > 5% on checkout-api, spike pattern",
  "alert_names": ["CheckoutErrorRateHigh", "CheckoutErrorsCritical"],
  "root_cause": "bad config in deploy #482",
  "fix": "rollback",
  "evidence_that_proved_it": ["error rate jumped 2 min after deploy #482"],
  "verified": true
}
```

Why the extra fields:

- `evidence_that_proved_it` — what actually confirmed the cause. The tool
  can tell the agent: "last time, this is what proved it."
- `alert_names` — all names this alert had. Solves renamed alerts.

## How the incident data grows by itself

After every real incident, a human replies in Slack: correct or wrong.

- wrong, and the real cause is known → new incident record
- every real incident → new eval fixture
- many matches → the tool learns which evidence helped

So every real incident improves three things: the incident data, the eval
set, and the tool's selection. Others can copy the code. They cannot copy
the incident history.

## Context files at scale

One file per service. The agent reads only the file of the alerted service,
so 100 services are no problem.

If one team's file becomes too big, that team prunes it in a PR. The file
holds notes and query names — pointers, not data — so it should stay small.
