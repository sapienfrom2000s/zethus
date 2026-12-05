# Architecture

## The pipeline

Every alert goes through the same steps:

```
alert → triage → investigate → propose → act
```

- **alert** — a webhook from PagerDuty/Alertmanager arrives
- **triage** — is this real or noise? how bad is it?
- **investigate** — read data, find the likely cause
- **propose** — say what should be done about it
- **act** — actually do it

The steps never change. What changes is how much the agent is allowed to do
at the end.

In the MVP, triage is not a separate step. The single LLM call does it
inside the investigate step (see [mvp.md](mvp.md)).

## Permission levels

How much the agent may do with its findings. Permission is granted one
level at a time. Each new level is a human decision, informed by the eval
scores (see testing.md).

| Level | What the agent may do | Where in the pipeline |
|---|---|---|
| 1. Summarize | report what it sees, no opinions | investigate |
| 2. Hypothesize | add "likely cause is X" with proof links | investigate |
| 3. Suggest fix | add "do Y" — a human still executes | propose |
| 4. Low-risk actions | do safe things itself (restart a pod); risky things still ask a human | act |
| 5. Closed loop | fix it, check the fix worked, write the postmortem draft; humans only review | act |

The MVP is at level 2.
