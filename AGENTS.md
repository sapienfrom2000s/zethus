# AGENTS.md

Instructions for AI agents (and humans writing docs here).

## Language

Use simple Indian English. No jargon-dropping.

- Short, direct sentences.
- Simple, everyday words. If a technical term is unavoidable, explain it in
  plain words the first time it is used.
- No idioms, no western-culture references, no corporate filler
  ("leverage", "synergy", "operationalize" — just say what the thing does).
- Write like you are explaining to a smart engineer who is new to the topic,
  not like you are showing off.
- No analogies or metaphors ("the agent earns its powers", "the tool is a
  seatbelt", "doors and locks"). Say the actual thing: eval scores must be
  good before the agent gets more permissions; RBAC is the real control,
  tool allowlists are only extra.
- Prefer tables and lists over long paragraphs.

This applies to all docs, comments, commit messages, issues, and PR
descriptions in this repo.

## Repo

- Always work in a branch. Never commit directly to `main`. Every change —
  docs, code, data files — goes through a pull request.
- The agent never merges a pull request. Merging is a human decision.
  The agent creates the PR, describes it, and waits.
- Decisions live in `docs/decisions/`, one file per decision, numbered
  (`0001-...`). Do not put decisions elsewhere.
- Design docs live in `docs/`, one topic per file, in plain words.
- `docs/design.md` is the overview and links to the rest.
