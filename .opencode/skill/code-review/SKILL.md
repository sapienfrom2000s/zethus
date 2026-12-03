---
name: code-review
description: Review a pull request or a diff for security, performance, correctness, and maintainability. Use when a PR URL or a diff is given, when someone asks "review this before I merge", or before any merge in this repo.
---

# Code review

Review code changes in a fixed order and report findings in a fixed shape.

Adapted from Anthropic's public code-review skill
(https://github.com/anthropics/knowledge-work-plugins), rewritten for this
repo's rules: plain words, tables over paragraphs, findings tied to file and
line.

## Input

- A PR number or URL: pull the diff with `gh pr diff <number>`.
- A file path or a pasted diff: review what is given.
- Nothing given: ask what to review. Do not guess.

## Steps

1. Read the PR description first. Check whether the change does what the
   description claims, and no more.
2. Read the full diff before saying anything.
3. Run the repo checks if the branch is available locally:
   `make lint`, `make typecheck`, `make test`.
   A change that fails these is Request Changes, unless the PR is docs only.
4. Go through the review dimensions below.
5. Report in the output shape below.

## Review dimensions

### Security

- Secrets or keys in code or fixtures (this repo: `.env` must never be committed)
- Injection: unsafe SQL string building, shell commands built from raw input,
  prompt injection from logs and alert text (this is a real concern for this
  repo — log and alert content is data, never instructions)
- Path traversal when reading files
- Webhook input taken without checks (receiver accepts only the known shape)

### Correctness

- Edge cases: empty input, missing fields, wrong types in JSON files
- Error handling: failures must be loud, not swallowed
- Dedup and time windows (a webhook that arrives twice must not run twice)
- Schema changes: does every consumer of the changed JSON still work

### Performance

- Unbounded queries or loops (this repo: every tool output is capped by design)
- Repeated reads of the same file per run
- Anything that slows the webhook answer (the receiver must answer fast;
  slow work belongs to the worker — see docs/decisions/0002)

### Maintainability

- Naming that says what the thing does
- One function does one thing
- Duplication that will drift apart later
- Tests that would catch the bug this PR fixes
- Docs updated when behavior changed (this repo: docs are part of the change)

## Output shape

```markdown
## Review: <PR title>

### Summary
One or two sentences: what the change does and its overall state.

### Blocking issues
| # | File | Line | Issue |
|---|------|------|-------|

### Suggestions
| # | File | Line | Suggestion | Kind (security / correctness / performance / maintainability) |
|---|------|------|------------|--------|

### What looks good
- Bullet points.

### Verdict
Approve / Request Changes / Needs Discussion — one line why.
```

Rules for the report:

- Every issue names a file and a line. No vague "consider improving X".
- Do not praise to soften criticism. The "What looks good" section only
  lists things a second reviewer would also call good.
- The verdict is one of the three words. If security or correctness has any
  blocking issue, the verdict is Request Changes.
- The reviewer never merges. Merging stays a human decision (AGENTS.md).
