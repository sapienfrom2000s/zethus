# Decision: a loop with a turn limit

Date: 2026-12-28
Status: decided

A turn is one call to the LLM.

## Approaches

1. **One LLM call.** Collect all data first, send it once, take the answer.
2. **A loop with no limit.** The LLM asks for more data until it is ready to
   answer.
3. **A loop with a turn limit.** Same as 2, but the code stops it after a
   fixed number of turns.

## Choice

Approach 3, with a limit of 10 turns. It was 5 at first.

## Why

- The cause can be in another service. An alert on `web-frontend` can come
  from `web-bff`. With one call, the LLM sees only the service in the alert.
- Collecting the data of every service first makes the input big, slow and
  costly. Most of it is not needed.
- Without a limit, one alert can run for a long time and cost a lot of money.
- The code counts the turns, not the LLM. An instruction in the prompt can be
  ignored.

## How it works

- The first turn still gets the alert, the service notes and the logs. A
  simple alert can end in one turn.
- The LLM can call three tools, listed in [security.md](../security.md).
- On the last turn it can only give the final answer.
- A failed LLM call also counts as a turn. The run stops at the second failed
  call.
- Every message is saved in the `messages` table.

## Revisit when

Many runs stop at the turn limit (`stop_reason` is `turn_limit` in the `jobs`
table), or the eval scores show that a different limit gives better answers.
