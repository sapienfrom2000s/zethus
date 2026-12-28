# Zethus

AI-native SRE agent.

Design: [docs/design.md](docs/design.md) — architecture, security, MVP scope, testing/evals.

## Flow (v0.2)

![Flow of one job in v0.2](docs/images/flow-v0.2.svg)

## Limitations

- **SQLite as the database.** Zethus can run on only one machine, because
  SQLite does not support many machines at the same time.
- **How much context to send.** We are still finding out how to send the LLM as
  little context as possible and still get a good analysis.
- **We do not know how often the answer is right.** There are no evals yet, and
  the confidence number comes from the LLM itself.
- **It sees only notes and logs.** It does not read metrics, deploys or code
  changes.
- **Private data can go to the LLM provider.** Log lines are sent as they are.
  Nothing removes passwords or customer data.
- **Log text can mislead the LLM.** A log line can have text that looks like an
  instruction, and the LLM may follow it.
- **Service notes are written by hand.** If the notes are old, the analysis can
  be wrong.
- **Many alerts at once.** One failure can fire many alerts. Zethus studies each
  one separately and does not join the answers.
- **It does not learn from past incidents.** Every analysis starts from zero,
  even if the same problem happened last week.
