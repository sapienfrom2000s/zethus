# Investigation

How one alert is handled, start to finish. Four steps.

## Step 1: collect the background first

Before any thinking happens, the agent reads from local files and the local
DB (fast, cheap, no external calls):

- what the service is and who owns it
- the team's notes for it: quirks and the fixed queries to use
- the 3 most similar past incidents
- what changed recently (deploys, config changes)
- which services depend on it

## Step 2: collect the live data, all at once

At the same time (not one by one), it runs the fixed queries against
Prometheus and Loki: current metrics, recent error logs. Each result is
small — a few numbers, at most 50 log lines.

## Step 3: let the LLM work in a loop

The first LLM call gets: the alert + the background + the live data. If this
is enough, the LLM answers at once. If not, it asks for more:

1. The LLM calls a tool, for example to read the logs of another service.
2. The code runs the tool and sends the result back.
3. This repeats until the LLM gives the final answer.

One LLM call is one turn. The code stops the loop in these cases:

| Case | `stop_reason` | Job status |
|---|---|---|
| The LLM gave a valid final answer | `answered` | done |
| No valid answer in 5 turns | `turn_limit` | failed |
| Two LLM calls failed | `error` | failed |

On the last turn the LLM cannot ask for more data. It can only give the final
answer. Every message is saved in the `messages` table. The reason for the
loop is in [0007-agent-loop.md](decisions/0007-agent-loop.md).

**The key rule: past incidents are hints, not answers.**

"This same error spike happened in March, it was a bad deploy" is a good
hint. But it must be checked against today's data: was there really a deploy
before the spike? Do today's logs match that pattern? If today's data says
no, the hint is dropped. The agent reports what the data shows, not what the
old incident says.

## Step 4: answer with proof

The LLM gives the final answer by calling the tool `submit_analysis`, with
this fixed JSON shape:

```json
{
  "hypothesis": "the likely cause, in one or two lines",
  "evidence": ["quotes of log lines or notes"],
  "confidence": 80,
  "next_step": "what the on-call person should do, in words"
}
```

`confidence` is a whole number from 1 to 100. If the shape is wrong, the error
goes back to the LLM and it can try again in the next turn.

The answer is written to the server log as one block.

One extra job for the LLM: if the data clearly shows known
noise (a flaky alert that always fires), the output says so and stops,
instead of making up a diagnosis.

## How this stays fast and cheap

| Trick | What it means |
|---|---|
| Collect in parallel | all lookups run at the same time, not one after another |
| Small outputs | a few numbers, 50 log lines, top 3 incidents — small inputs mean fast, cheap LLM calls |
| Cache the fixed part | the instructions + service background are the same every time for a service; providers charge much less for repeated text, so we mark it as "already seen" |
| Code before the LLM | reading the webhook, picking the service name, noticing "this alert fired 10 minutes ago" — all plain code, free and instant. The LLM only does the one job code cannot: "what is the likely cause" |
| Local data with timestamps | the events DB is local (instant to read), but every stored item shows *when* it was collected, so nobody quietly trusts stale data. If fresh data matters, the agent queries the live source instead |
