# Zethus

AI-native SRE agent.

Design: [docs/design.md](docs/design.md) — architecture, security, MVP scope, testing/evals.

## Flow (v0.2)

![Flow of one job in v0.2](docs/images/flow-v0.2.svg)

## Screenshots

The data in these screenshots is only an example.

All jobs:

![Page with the list of all jobs](docs/images/jobs-page.png)

One job, with the alert, the result and each step of the analysis:

![Page of one job](docs/images/job-page.png)

## Limitations

- **SQLite as the database.** Zethus can run on only one machine, because
  SQLite does not support many machines at the same time.
- **How much context to send.** We are still finding out how to send the LLM as
  little context as possible and still get a good analysis.
- **We do not know how often the answer is right.** There are no evals yet, and
  the confidence number comes from the LLM itself.
- **It sees only notes and logs.** It does not read metrics, deploys or code
  changes.
- **Only Loki is supported for logs.** We need to add more integrations in the
  future.
- **Only OpenCode is supported for the LLM.** We need to support more providers in
  the future.
- **Private data can go to the LLM provider.** Log lines are sent as they are.
  Nothing removes passwords or customer data.
- **Service notes are written by hand.** If the notes are old, the analysis can
  be wrong.
- **It does not learn from past incidents.** Every analysis starts from zero,
  even if the same problem happened last week.

## Setup

You need [uv](https://docs.astral.sh/uv/), [just](https://github.com/casey/just),
Docker, and an [OpenCode](https://opencode.ai) API key.

1. Install the packages:

   ```bash
   just setup
   ```

2. Start a local Loki with sample logs. Keep it running:

   ```bash
   just stream-logs
   ```

3. In a second terminal, set the LLM and start the server:

   ```bash
   export LLM_BASE_URL=<the OpenCode API address, without /chat/completions (the OpenAI standard path)>
   export LLM_API_KEY=<your OpenCode key>
   export LLM_MODEL=<the model name>
   just serve
   ```

4. In a third terminal, send a sample alert:

   ```bash
   curl -X POST http://127.0.0.1:8080/webhook/alertmanager \
     -H 'Content-Type: application/json' \
     -d '{"alerts": [{"status": "firing", "startsAt": "'$(date -u +%Y-%m-%dT%H:%M:%SZ)'",
          "labels": {"alertname": "HighErrorRate", "service": "web-bff", "severity": "critical"},
          "annotations": {"summary": "web-bff returns errors on 12% of requests"}}]}'
   ```

The analysis comes in the server log after some seconds.

## Front end

The first page shows all jobs, newest first. Click a job to see how it was
analysed. The code is in `web/`. You need [Node.js](https://nodejs.org) 24.

```bash
just web-setup
just web
```

Keep `just serve` running in another terminal, because the page gets the jobs from
it. Then open http://localhost:5173.

**There is no login.** Anyone who can reach the server can see all jobs and their
log lines. So the server must be reachable only from your machine or a private network. `just serve`
listens only on your machine by default.

Checks:

| Command | What it does |
|---|---|
| `just web-format` | Formats the code with Prettier |
| `just web-check` | Checks format, lint and types, and runs the unit tests |
| `just web-test-browser` | Builds the front end and tests it in Chrome (Chrome must be installed) |

`just web-setup` also turns on a git hook. It runs the same checks as `just web-check`
before a commit that changes `web/`.

## License

Zethus uses the [Apache License 2.0](LICENSE). If you share zethus, or something
made from it, keep the credit in [NOTICE](NOTICE).

The JetBrains Mono font has its own license, the
[SIL Open Font License 1.1](web/src/assets/jetbrains-mono-license.txt).
