# Decision: the reply goes to the server log

Date: 2026-12-17
Status: decided

## Approaches

1. **Post to Slack.** The agent sends one thread per alert with a Slack token
   or webhook.
2. **Write to the server log.** The agent prints the reply with the normal
   log lines, and a person reads the log.

## Choice

Approach 2, for now.

## Why

- It needs no token, no channel and no Slack app.
- The whole run can be followed in one place: the job starts, the reply is
  printed, and the next job follows.
- The pipeline can be tested end to end before any extra system is connected.

## Revisit when

The on-call person needs the reply without reading the server log. Then the
same reply text is sent to Slack or another chat tool.
