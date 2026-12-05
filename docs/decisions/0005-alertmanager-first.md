# Decision: Alertmanager webhook first

Date: 2026-12-05
Status: decided

## Choice

The first webhook is the Alertmanager webhook. PagerDuty comes later, as a
second path.

## Why

- The stack already uses Prometheus and Loki, and Alertmanager sends
  Prometheus alerts. No extra service is needed to test it.
- The payload is plain JSON. The service name is one label (`service`), so
  reading it is plain code.
- Alertmanager is free to run on a laptop, so fixtures can be recorded
  without a paid account.

## What the receiver does with a payload

- Each firing alert in the payload becomes one pending row in the `jobs` table.
- An alert with no `service` label is skipped: we cannot map it to a service.
- A resolved alert is skipped: there is nothing to investigate.
- The same alert again within the dedup window (15 minutes by default) gets
  no new row.

## Revisit when

PagerDuty is the pager in use. Then add a second path that reads the
PagerDuty payload and returns the same fixed alert shape. Nothing else in
the pipeline changes.
