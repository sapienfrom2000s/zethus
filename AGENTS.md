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

## Code

1. **Avoid complexity.** The fewest moving parts that solve the issue.
   No abstraction until two real places use it. No config options for
   needs that do not exist yet. Plain functions, explicit JSON in and
   out — no framework magic.
2. **Keep it simple.** A new engineer reads a function in one pass and
   can say what it does. Small functions, one thing each. Boring code,
   no clever tricks.
3. **You ain't going to need it.** Build only what the current issue
   asks for. No "for later" hooks, no "someone might want" options.
   When tempted to add something just in case: do not add it.
4. **Write less.** Documentation says only what a reader needs to run
   or change the thing. Add a code comment or a docstring only where the
   code is hard to read. Never repeat what the code already says, and
   never describe what may be built later.
5. **Simple over clever.** Always pick the simple way, not the clever
   way, in every part of the code: loops, conditions, expressions, names.
   A plain `for` loop beats a one-line shortcut. An `if` block beats a
   nested one-liner. One extra line is fine. Use a short or advanced form
   only when it is easier to read than the plain form.
6. **Ask before you pick an approach.** A problem often has more than one
   way to be solved: with or without a new dependency, with one library or
   another, with a helper thread or `async`. When one way has a real gain
   over the other, do not pick alone. Show the user both ways, say what
   each costs, and wait for the answer.

## Repo

- Always work in a branch. Never commit directly to `main`. Every change —
  docs, code, data files — goes through a pull request.
- The agent never merges a pull request. Merging is a human decision.
  The agent creates the PR, describes it, and waits.
- Decisions live in `docs/decisions/`, one file per decision, numbered
  (`0001-...`). Do not put decisions elsewhere.
- Design docs live in `docs/`, one topic per file, in plain words.
- `docs/design.md` is the overview and links to the rest.
