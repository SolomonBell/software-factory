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
   date. A task is finished when its result is on that branch. Do the held-back
   tasks last. They get one result together, so if you can't find their folders
   when you continue, do all of them again.
   - Make a git worktree of the commit on main where this branch started, and use
     `factory benchmark --root WORKTREE` for every `factory benchmark` command below. A
     result names the commit of its folder, so all results of a run must come from one
     commit that doesn't change.
   - Start every agent as a general agent, with the text of its file in that worktree as
     its instructions. Choose its model as `/run-task` says. `/improve-factory` works the
     same way, so it can use this run as its first round.
2. **Do each task**, one at a time, in a new folder outside this repo. Put the
   held-back ones in one folder, each in a folder with the task's name:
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
3. **Score.** Run `factory benchmark score TASK FOLDER` after each task, or
   `factory benchmark score-held-back FOLDER` once, after all the held-back ones.
   Add the line it prints to `benchmark/results.jsonl` as it is, then commit and
   push the branch, so a usage limit can't lose it. Don't try a task again because
   its score is low. If the command gives an error instead of a score, fix the
   cause, such as Node missing.
4. **Open one pull request** when every task has a result. Say how many tasks were
   solved, how many of those were held back, which models did the work, and how this
   compares with the last run. Never write how a single held-back task went, there or in
   a message.
