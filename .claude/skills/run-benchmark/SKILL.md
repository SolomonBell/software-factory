---
name: run-benchmark
description: Scores the factory by letting its agents redo tasks it finished before, then checking the results with hidden tests. Use only when the owner asks to run or continue the benchmark.
---

# Run the benchmark

You coordinate, as in `/run-task`, but nothing here touches GitHub until the
results are saved. `docs/benchmark.md` explains the idea.

A full run is ten tasks, so it uses a lot of the weekly allowance. If
`benchmark/results.jsonl` on the main branch has a finished run from the last
seven days, say so and stop.

**Never read a `check.py`, and never tell an agent about this benchmark, its
checks or the real solution.** If you did read one, stop, because the score would
be worth nothing.

## Steps

1. **Start or continue.** Work from this repo's main branch and use the `factory`
   command installed from it. Look on GitHub for a branch `claude/benchmark-DATE`
   without a merged pull request and continue from it, or create one with today's
   date. A task is finished when its result is on that branch. Held-back results
   don't say which task they are for, so do those tasks in the order of
   `factory benchmark list`, and count.
2. **For each task**, one at a time, in a new folder outside this repo:
   - `factory benchmark prepare TASK FOLDER`
   - Make a virtual environment for that folder alone and run its `setup` command
     in it. Every agent must use that environment, because the `factory` command
     on your own path already contains the solution.
   - Give `benchmark/TASK/task.md` to the `planner`, then the `builder`, then the
     `reviewer`, with the steps, checks and limits of `/run-task`. Use the branch
     `claude/factory-N` in FOLDER, with the issue number from
     `benchmark/tasks.toml`. Tell each agent to work only in FOLDER and not to
     look at GitHub, other folders or installed copies of the project.
   - If an agent asks a question or gets stuck, don't answer it. Commit what
     there is and score that.
   - `factory benchmark score TASK FOLDER`. Add the line it prints to
     `benchmark/results.jsonl` as it is, then commit and push the branch, so a
     usage limit can't lose it. Don't try a task again because its score is low.
3. **Open one pull request** when every task has a result. Say how many tasks were
   solved, how many of those were held back, and how this compares with the last
   run. Never write which held-back task failed, there or in a message.
