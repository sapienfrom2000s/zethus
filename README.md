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

## Evals on a real cluster

An eval checks if the analysis from Zethus is right. Sample data is not enough
for this. So we run Zethus on a real Kubernetes cluster, break things there on
purpose, and see if it finds the cause.

How it is set up:

| Part | What it does |
|---|---|
| Kubernetes cluster on a mini PC at home | Runs Zethus and the services that we break. Its setup is in [proxmox-local](https://github.com/sapienfrom2000s/proxmox-local) |
| Prometheus and Alertmanager | Prometheus collects metrics and finds problems. Alertmanager sends the alerts |
| Loki | Keeps the logs that Zethus reads |
| ArgoCD | Deploys each new version of Zethus after it is merged to `main` and the tests pass. So we always check the latest version |

For each eval:

1. We break one thing in the cluster, for example stop a database. So we know the
   real cause.
2. Prometheus sees the problem, and Alertmanager sends the alert to Zethus.
3. Zethus reads the service notes and the logs, and gives its analysis.
4. We compare the analysis with the real cause.
5. We save the alert, the logs and the real cause. Then we can run the same case
   again after each change of the prompt or the model, and see if the answers get
   better or worse.

What is done now:

| Part | Status |
|---|---|
| Zethus runs on the cluster, with Postgres | Done |
| Each merge to `main` is deployed by itself, after the tests pass | Done |
| Zethus can reach Loki and the LLM | Done |
| Zethus can find the logs of one service | Not done: the logs in the cluster have no `service` label |
| Alertmanager sends alerts to Zethus | Not done |
| Service notes for the services in the cluster | Not done: the notes describe a sample shop |
| Break things on purpose, and save the cases | Not done |

How the evals are scored: [docs/testing.md](docs/testing.md).

## Setup

You need [uv](https://docs.astral.sh/uv/), [just](https://github.com/casey/just),
Docker, and an [OpenCode](https://opencode.ai) API key.

1. Install the packages:

   ```bash
   just setup
   ```

2. Create the database tables. Run this again after each update of Zethus:

   ```bash
   just migrate
   ```

3. Copy the service notes and the dependency graph from `data/` to the database.
   Run this again when you change these files:

   ```bash
   just load-context
   ```

4. Start a local Loki with sample logs. Keep it running:

   ```bash
   just stream-logs
   ```

5. In a second terminal, set the LLM and start the server:

   ```bash
   export LLM_BASE_URL=<the OpenCode API address, without /chat/completions (the OpenAI standard path)>
   export LLM_API_KEY=<your OpenCode key>
   export LLM_MODEL=<the model name>
   just serve
   ```

6. In a third terminal, send a sample alert:

   ```bash
   curl -X POST http://127.0.0.1:8080/webhook/alertmanager \
     -H 'Content-Type: application/json' \
     -d '{"alerts": [{"status": "firing", "startsAt": "'$(date -u +%Y-%m-%dT%H:%M:%SZ)'",
          "labels": {"alertname": "HighErrorRate", "service": "web-bff", "severity": "critical"},
          "annotations": {"summary": "web-bff returns errors on 12% of requests"}}]}'
   ```

The analysis comes in the server log after some seconds.

### Postgres

Zethus uses a SQLite file by default. To use Postgres, set its address before you
start the server. `just postgres` starts a local one:

```bash
just postgres
export ZETHUS_DATABASE_URL=postgresql+psycopg://zethus:zethus@localhost:5432/zethus
just migrate
just load-context
just serve
```

To run the tests on Postgres also, set `ZETHUS_TEST_DATABASE_URL`. Use a separate
database for this, because the tests delete all its tables.

## Front end

The first page shows all jobs, newest first. Click a job to see how it was
analysed. The code is in `web/`. You need [Node.js](https://nodejs.org) 24.

```bash
just web-setup
just web
```

Keep `just serve` running in another terminal, because the page gets the jobs from
it. Then open http://localhost:5173.

You must sign in to see the jobs. There is no sign-up page. Add a user with this
command. It asks for a password:

```bash
just add-user <email>
```

`just serve` listens only on your machine by default.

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
