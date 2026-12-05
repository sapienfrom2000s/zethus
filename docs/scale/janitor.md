# Janitor

A cleanup job that keeps the repo and the agent's knowledge healthy. It runs
on a schedule (daily or weekly). It never writes directly — it opens PRs,
and humans review them.

Not in the MVP. This is the design for later, kept here so the idea is not
lost.

## What it checks (plain code, no LLM)

| Check | What it does when it finds a problem |
|---|---|
| service in `graph.json` with no context file | opens a PR with a stub file, so the gap is visible |
| incident record missing fields (`evidence_that_proved_it`, `verified`) | opens a PR with the missing fields marked, asks the owner to fill them |
| context file query that no longer works (metric renamed, log label changed) | opens a PR proposing the fix, or an issue if it cannot tell what changed |
| state file not updated for a long time (service is dead or file is stuck) | opens a PR removing the dead service, or an issue |
| alert name seen in recent jobs but present in no incident's `alert_names` | opens an issue: "this alert is unknown to us, worth an incident record?" |

## What it proposes after a real incident

This part may use one LLM call, with the same rules as the main agent
(small input, fixed output shape):

- a draft incident record from the job table + the Slack feedback
  ("correct"/"wrong" and the real cause)
- an update to the service's context file: new known issue, a new fixed
  query if a useful one was missing
- an eval fixture for the new incident

All of it lands as one PR per incident, with a short description: what
changed, why, and which job/incident it comes from.

## Rules

1. It never merges. Humans review every PR.
2. It never edits the main agent's code or prompt — only the data files
   (graph, context, incidents, fixtures).
3. Its checks are cheap: plain code first, at most one LLM call, and only
   when a real incident needs summarizing.
4. Every PR says which incident or check it comes from, so a reviewer can
   verify.
5. Drafts carry log content as quoted data, never as normal text — rows
   in the job table can contain fake instructions, same as in security.md.

## Guards against PR fatigue

The known failure of cleanup bots: too many PRs, people stop reading them.
A rubber-stamped PR is worse than none, because a wrong record quietly
poisons the knowledge base.

- **Most findings become issues, not PRs.** A PR only when it can propose a
  real fix (stub file, missing fields marked). "This query is broken, don't
  know why" → an issue.
- **Low frequency, batched.** Weekly. Mechanical fixes in one PR; the rest
  as one issue list.
- The janitor writes drafts. Humans write knowledge — the reviewer is the
  real filter.

## Build order

1. Plain-code checks first (file exists, fields present, query works). They
   catch most rot.
2. The LLM part (drafting incident records from a job) only after the
   checks are trusted.
