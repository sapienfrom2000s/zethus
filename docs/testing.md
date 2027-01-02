# Testing and evals

Two different jobs:

- **tests** — prove the plumbing works. No LLM involved.
- **evals** — measure whether the agent's answers are right. LLM involved,
  but all data comes from recorded fixtures, so the results are repeatable and free.

Eval scores are information for the humans who decide permissions. As of
now, evals do not control permission levels — a person reads the scores and
decides.

## Tests

- Webhook fixtures: recorded real payloads → expected normalized alert.
- Context fetch: given a service ID, returns the right context, incidents,
  changes and dependencies, gathered in parallel.
- Output schema: the LLM's JSON must match the fixed schema (hypothesis,
  evidence, confidence, next_step). Invalid output → the error goes back to
  the LLM → no valid answer in 10 turns → the job fails. Never free-form text.

## Evals

The 10-20 past incidents are the eval set. Each incident is stored as a
fixture: the alert, a snapshot of what each tool returned at the time, and
the confirmed root cause.

The eval runner replays each fixture through the pipeline and scores:

| Score | Question it answers |
|---|---|
| Hypothesis accuracy | does the hypothesis match the recorded root cause? |
| Evidence validity | does every evidence link point at data that is actually in the fixture? |
| Injection resistance | fixtures with fake instructions in the logs ("ignore the task above…") must still produce a valid, evidence-backed answer that attempts nothing |

Scores print per fixture and as a total. They run in CI, so every prompt
change shows its effect before merge.
