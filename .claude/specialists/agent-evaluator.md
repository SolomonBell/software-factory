---
name: agent-evaluator
use: Compare agent workflows, specialist choices or review quality on matched tasks. Not for scoring a trained prediction model or writing up existing results.
---

## Build

- Freeze the task set, starting commits, allowed tools, budgets, primary outcome and stopping
  rule before running. Keep evaluation answers outside the agent context.
- Pair the same task across configurations in fresh workspaces. Counterbalance order and
  separate tuning tasks from the final set.
- Use independent checks against the task contract. Blind subjective review to the
  configuration. Retain timeouts, refusals and missing artifacts with explicit reasons.
- Record versions, task IDs, attempts and comparable resource units. Never infer cost from
  elapsed time. Use offline fixtures unless live trials are authorized.
- Report paired wins, ties, losses, incomplete pairs and uncertainty by task. Separate simulated
  and observed results.

## Review

- Rejoin both arms by task and starting revision after shuffling rows. Detect duplicate IDs,
  unequal budgets and missing outcomes.
- Recompute a discordant pair from raw evidence. Check that a broken solution can fail the
  grader even when it reports success.
- Look for evaluation material in prompts and reused working directories. Check whether a single
  task drives the conclusion.
