# Zethus — Design (overview)

Zethus is an SRE agent. When an alert fires, it reads your systems, finds the
likely cause, and writes one clear reply to the server log.

**The core idea: permissions are few, and granted slowly.**

It starts small: it can only read, and it only talks (one reply in the server
log per alert). Every bigger permission — suggesting fixes, restarting pods, rolling
back deploys — is granted one at a time, by a human reading the eval scores
on recorded past incidents. Never "we trust it now because time passed."

The other pages, one topic each:

- [architecture.md](architecture.md) — the pipeline and the permission levels
- [knowledge.md](knowledge.md) — what the agent knows and where that
  knowledge comes from
- [security.md](security.md) — what keeps it safe
- [investigation.md](investigation.md) — how one alert is handled, start to
  finish (and how it stays fast)
- [mvp.md](mvp.md) — the small first version: what we build, in what order,
  what we delay
- [testing.md](testing.md) — how we prove it works, and how we measure if it
  is right
- [scale/](scale/) — what happens as data and usage grow (one topic per
  file)
- [decisions/](decisions/) — one file per decision (language: Python is
  `0001-python.md`)
