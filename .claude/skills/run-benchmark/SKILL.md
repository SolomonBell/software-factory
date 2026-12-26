---
name: run-benchmark
description: Scores the factory by letting its agents redo tasks it finished before, then checking the results with hidden tests. Use only when the owner asks to run or continue the benchmark.
---

# Run the benchmark

You coordinate, as in `/run-task`, but nothing here touches GitHub until the
results are saved. `docs/benchmark.md` explains the idea.

A full run is six long tasks, so it uses a lot of the weekly allowance. If
`benchmark/results.jsonl` on the main branch has a finished run from the last
seven days, and `benchmark/tasks.toml` had the same tasks then, say so and stop.

**Never read a `check.py`, and never tell an agent about this benchmark, its
checks or the real solution.** If you did read one, stop, because the score would
be worth nothing.

## Steps

1. **Start or continue.** Work from this repo's main branch and use the `factory`
   command installed from it. Look on GitHub for a branch `claude/benchmark-DATE`
   without a merged pull request and continue from it, or create one with today's
   date. A task is finished when its result is on that branch. The held-back tasks
   get one result together, so if you can't find their folders when you continue, do
   all of them again.
   - Make one folder, called SOLUTIONS here, for everything that contains the finished
     code: a new clone of this repo on your branch, a git worktree of the commit on main
     where the branch started, and a virtual environment in which you run
     `pip install WORKTREE pytest`. Use `factory benchmark --root WORKTREE` for every
     `factory benchmark` command below. A result names the commit of its folder, so all
     results of a run must come from one commit that doesn't change.
   - Copy what you need while SOLUTIONS is away to another folder: the worktree's
     `.claude` folder, `benchmark/tasks.toml` and every `task.md`, but no `check.py`.
   - Delete all other copies of this repo and of the `factory` command that this session
     has, such as the clone it started in, after making sure that nothing in them is
     missing on GitHub. If this session runs on the owner's computer, delete nothing.
     Stop and say that the benchmark needs a cloud session.
   - Start every agent as a general agent, with the text of its file in that copy as
     its instructions. Choose its model as `/run-task` says.
2. **Do each task**, one at a time and in the order of `benchmark/tasks.toml`, in a new
   folder outside SOLUTIONS. Put the held-back ones in one folder, each in a folder
   with the task's name:
   - `factory benchmark prepare TASK FOLDER`
   - Delete SOLUTIONS before the first agent starts, so that no agent can come across
     the solution. Make it again, in the same way, only when no agent is working.
   - Make a virtual environment for that folder alone and run its `setup` command
     in it. Every agent must use that environment.
   - Before the builder starts, make a second environment for the `factory` commands
     that you run yourself as `/run-task` says. Run `pip install FOLDER` in it, without
     `-e`, so that the work can't change the checks that judge it.
   - Give the task's `task.md` to the `planner`, then the `builder`, then the
     `reviewer`, with the steps, checks and limits of `/run-task`. Use the branch
     `claude/factory-N` in FOLDER, with the issue number from
     `benchmark/tasks.toml`. Tell each agent to work only in FOLDER and not to
     look at GitHub, other folders or installed copies of the project.
   - The reviewer works in FOLDER too, because the `factory` of these old versions can't
     make a copy or check for changes. Do the check yourself: before and after the
     review, `git rev-parse HEAD` must give the same commit, and
     `git status --porcelain --untracked-files=all` must show nothing. If not, commit
     nothing of it, and stop the run and say so. There is no run name, so nothing is
     recorded, also not why a review sent work back.
   - If an agent asks a question or gets stuck, don't answer it. Commit what
     there is and score that.
3. **Score.** Run `factory benchmark score TASK FOLDER` after each task, or
   `factory benchmark score-held-back FOLDER` once, after all the held-back ones.
   Add the line it prints to `benchmark/results.jsonl` as it is, then commit and
   push the branch, so a usage limit can't lose it. Then delete the task's folder,
   its `-origin.git` folder and its environments, because later agents could find
   answers there. Delete what its agents left in other places too, such as scratch files
   in `/tmp`. Don't try a task again because its score is low. If the command gives
   an error instead of a score, fix the cause, such as Node missing.
4. **Open one pull request** when every task has a result. Say how many tasks were
   solved, how many of those were held back, which models did the work, and how this
   compares with the last run, if that one had the same tasks. If an agent seems to have
   looked up a solution, say so. Never write how a single held-back task went, there or in
   a message.
