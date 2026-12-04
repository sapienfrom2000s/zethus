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
