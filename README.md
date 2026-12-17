# Zethus

AI-native SRE agent.

Design: [docs/design.md](docs/design.md) — architecture, security, MVP scope, testing/evals.

Agent skills live in `.opencode/skill/`. `code-review` reviews a PR or a
diff before merge.

## Setup

Packages are installed with [uv](https://docs.astral.sh/uv/). Commands are run with [just](https://github.com/casey/just) (`brew install just`).

```bash
just setup   # same as `uv sync`
just test
```

## Flow (v0.1)

![Flow of one run in v0.1](docs/images/flow-v0.1.png)

## Start the server

```bash
just serve   # listens on http://127.0.0.1:8080
```

It takes one endpoint: `POST /webhook/alertmanager`. Point an Alertmanager
webhook receiver at it.

Optional environment variables:

| Variable | What it does |
|---|---|
| `ZETHUS_WEBHOOK_TOKEN` | If set, requests must send `Authorization: Bearer <token>`. Leave unset only for local runs. |
| `ZETHUS_DEDUP_MINUTES` | Same alert again within this many minutes gets no new job. Default 15. |
| `ZETHUS_DB_PATH` | Path of the SQLite file. Default `zethus.sqlite3`. |

Send a sample alert:

```bash
curl -X POST http://127.0.0.1:8080/webhook/alertmanager \
  -H 'Content-Type: application/json' \
  --data @tests/fixtures/alertmanager/firing_one.json
```
