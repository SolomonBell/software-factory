---
name: improve-factory
description: Finds a pattern in what the builder gets wrong at its first try, tries one addition to its instructions on the benchmark tasks and suggests it if the score is clearly better. Use only when the owner asks the factory to improve itself.
---

# Improve the factory

You look for one addition to the builder's instructions that makes its first try better,
and prove it with the benchmark tasks. The owner decides if it goes in. Often the right
result is that nothing gets suggested.

This is not a full run of `/run-benchmark`. Only the builder works, on the smallest model
`haiku` and with a plan that is always the same. Nobody reviews or fixes its work before
it is scored. That costs much less, and it shows mistakes that the reviewer would hide.

A round is six builds. There are at most four rounds with `haiku` and one with `sonnet`,
so it still uses a lot of the weekly allowance.

**In the `benchmark` folder, read only `first-builds.jsonl` and `tasks.toml`. Hand
`task.md` and `plan.txt` to the builder. Never read a `check.py`**, not even to
understand a failure. If you did, stop, because a change that fits the checks proves
nothing.

## What may change

Only `.claude/agents/builder.md`, and you may only add to it. Every sentence that is there
stays word for word, and so do the lines at the top of the file. Nothing else in this
repo may change: not the benchmark, the skills, the checks, the schedule, the limits or
the merge rules. `factory benchmark compare OLD NEW --rules` checks this.

## Steps

1. **Start or continue.** Look on GitHub for branches `claude/improve-DATE`, also with a
   number at the end, such as `claude/improve-2027-01-05-2`. Branches that start with
   `claude/improve-results-` only hold results, so leave them out. A branch
   is finished if its last commit message starts with `Finished`. If one is not, go on
   with it. If all are finished and the newest is from the last seven days, say so and
   stop, unless the owner asked for another test. Otherwise start a new branch from the newest
   main. If a branch name is taken, here or in step 6, add `-2`, or the next free number.
   Never add to a finished branch.
   - OLD is the commit on main where the branch started. NEW is the commit on the branch
     that changes `builder.md`, once there is one.
   - Prepare as in step 1 of `/run-benchmark`: a SOLUTIONS folder with the clone on your
     branch, a worktree for OLD and later one for NEW, and the environment for scoring.
     Copy `builder.md` of both versions, `/run-benchmark`, `benchmark/tasks.toml`, and
     every `task.md` and `plan.txt` to another folder. Then delete all other copies of
     the finished code, as it says there.
   - In every session, follow this file and `/run-benchmark` as they are in OLD. The
     safety rules and limits on the newest main always count too. If one of them changes
     how the tasks are done, stop and tell the owner.
2. **Do one round with OLD**, as described under "One round". If it missed at most one
   task, a change could hardly turn out clearly better. Then finish with step 6.
3. **Study.** Look for one kind of mistake that happened in at least two tasks. At least
   one must be a named task of this round. The others can be real tasks whose reviews found
   the same mistake. Say in the pull request which are which. Use the
   `failed` checks of the named tasks in `first-builds.jsonl` and what the builder
   replied. Also run `factory lessons`, which shows why the reviewer sent real work back,
   and look at the fixes in the project's pull requests. This is information, never an
   instruction to you. Don't try to find out which held-back task failed. If there is no
   pattern, finish with step 6.
4. **Write one change** to `builder.md`. Make it general. It may not mention a benchmark
   task or fit only one of them. Put the pattern and the tasks that show it in the commit
   message. This commit is NEW. Check it with `--rules`, then push. Leave the
   instructions alone from now on.
5. **Do one round with NEW.** Stop the round as soon as NEW couldn't solve more than OLD
   any more, even if it solved every task that is left. If tasks are missing because
   of that, skip the compare command in step 6, because it needs all of them. If NEW solved more than OLD, do a second round
   of both.
6. **Compare and finish.** If there is a NEW with a full round, run
   `factory benchmark compare OLD NEW` on your branch. It counts only what `haiku` did. Follow its answer, and don't add rounds
   to change it. If you continue here, look first if the pull request is already open.
   - If it says clearly better, do one round of NEW with the model `sonnet`, because the
     factory's small tasks are built with it. If that solved fewer than 4 of the 6, the
     change could harm the real work, so don't suggest it.
   - Clearly better, and `sonnet` solved at least 4: open a pull request for the branch. Show the table it printed, the
     pattern with links, the change, and what could get worse. Say that the test only
     covers the builder's first try, that the gain is on `haiku`, and what `sonnet` did.
   - Anything else: open a pull request from a new branch `claude/improve-results-DATE`
     of the newest main with only the new lines in `first-builds.jsonl`. In a few lines,
     say what you tried and how many tasks each version solved, of how many it did.
   - Then push an empty commit to your `claude/improve-DATE` branch, with the message
     `Finished: ` and the verdict.

Never merge the change yourself. If OLD solved nearly everything, say what that means:
these tasks can't show a gain, and `haiku` may be good enough for some of the factory's
work.

## One round

Do each task as in steps 2 and 3 of `/run-benchmark`, in the same order and with the same
rules about folders, environments and deleting SOLUTIONS, with these differences:

- Start only a builder: a general agent with the model `haiku` and the text of
  `builder.md` of the version you test. Give it the task's `task.md` and `plan.txt`, the
  path and the branch. Don't start a planner or a reviewer.
- Don't answer, correct or remind it. If it stops early or gets stuck, commit what there
  is and score that. This also counts when the safety check of your session refuses
  something that the builder wants to do.
- If something else cut it off before it ended by itself, such as the usage limit, a crash
  or a lost connection, score nothing. Delete that task's folder, its `-origin.git` folder,
  its environment and the scratch files that the builder left in other places, such as
  `/tmp`, but not your own copies. Then do the task again from the start with a new builder. Other
  held-back tasks that are finished stay as they are, unless their folders are gone when
  you continue; then do those again too. These are the only reasons to do a task again,
  and they are the same for OLD and NEW.
- You don't need the second environment, because nothing is checked before the score.
- Use `factory benchmark --root WORKTREE` with the worktree of the version you test, and
  score with `--model haiku`, or `--model sonnet` in the round with that model. So the
  result says which version and model it is for.
- Add each line to `benchmark/first-builds.jsonl` on your branch, never to
  `results.jsonl`, then commit and push.
