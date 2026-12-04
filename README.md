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

## Run the webhook receiver

```bash
just run-receiver            # listens on http://127.0.0.1:8080
```

It takes one endpoint: `POST /webhook/alertmanager`. Point an Alertmanager
webhook receiver at it. Each firing alert gets one pending row in the run log
(`zethus.sqlite3` in the current folder). The investigation is not built yet.

Optional environment variables:

| Variable | What it does |
|---|---|
| `ZETHUS_WEBHOOK_TOKEN` | If set, requests must send `Authorization: Bearer <token>`. Leave unset only for local runs. |
| `ZETHUS_DEDUP_MINUTES` | Same alert again within this many minutes gets no new run. Default 15. |
| `ZETHUS_DB_PATH` | Path of the SQLite file. Default `zethus.sqlite3`. |

Try it by hand:

```bash
curl -X POST http://127.0.0.1:8080/webhook/alertmanager \
  -H 'Content-Type: application/json' \
  --data @tests/fixtures/alertmanager/firing_one.json
```
