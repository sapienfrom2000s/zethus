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

## Run in Docker

The settings go in a file named `.env`. Git ignores it. Do not put quotes around
the values:

```
ZETHUS_DATABASE_URL=postgresql+psycopg://zethus:zethus@postgres:5432/zethus
ZETHUS_WEBHOOK_TOKEN=<a long random text>
LOKI_URL=http://loki:3100
LLM_BASE_URL=<see Setup>
LLM_API_KEY=<see Setup>
LLM_MODEL=<see Setup>
```

Build the two images, and start Loki and Postgres:

```bash
docker build -t zethus-backend .
docker build -t zethus-web web
docker compose up -d
```

Create the tables and load the service notes, then start the back end and after it the front end:

```bash
docker run --rm --network zethus_default --env-file .env zethus-backend alembic upgrade head
docker run --rm --network zethus_default --env-file .env zethus-backend python scripts/load_context.py
docker run -d --name zethus-backend --network zethus_default --env-file .env -p 127.0.0.1:8080:8080 zethus-backend
docker run -d --name zethus-web --network zethus_default -p 127.0.0.1:8000:80 zethus-web
docker exec -it zethus-backend python -m zethus.add_user <email>
```

Then open http://localhost:8000.

- `zethus_default` is the network that `docker compose` makes when the repo folder
  is named `zethus`. For another folder name, change it.
- Keep the container name `zethus-backend`. The front end sends `/api` to that name.
- If you make the back end container again, run `docker restart zethus-web` after it.

## License

Zethus uses the [Apache License 2.0](LICENSE). If you share zethus, or something
made from it, keep the credit in [NOTICE](NOTICE).

The JetBrains Mono font has its own license, the
[SIL Open Font License 1.1](web/src/assets/jetbrains-mono-license.txt).
