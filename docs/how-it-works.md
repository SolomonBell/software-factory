# How it works

The software factory turns a GitHub issue into a pull request. Claude agents plan,
build and review the work. A person picks the tasks and decides what goes in.

```mermaid
flowchart TD
    issue["Issue<br/>the owner adds ready"] --> claim["Claim<br/>one run at a time"]
    claim --> plan[Plan]
    plan --> build[Build]
    build --> checks["Checks<br/>tests, protected files, secrets"]
    checks -- fail --> build
    checks -- pass --> review[Review]
    review -- changes needed --> build
    review -- approved --> pull["Pull request<br/>GitHub checks again"]
    pull --> merge["Merge<br/>the owner decides"]
    plan -- questions --> owner["Back to the owner<br/>needs-owner label"]
    build -- stuck --> owner
    review -- not approved after two rounds --> owner
```

## One task, from issue to merge

1. **Issue.** The owner fills in the [task form](../.github/ISSUE_TEMPLATE/task.yml)
   and adds the `ready` label.
2. **Claim.** [`/run-queue`](../.claude/skills/run-queue/SKILL.md) asks
   [`factory next`](../src/software_factory/queue.py) for a task. Unfinished work
   goes first, then the oldest issue. The claim is saved in the
   [run log](../src/software_factory/runlog.py). Typing `/run-task 12` starts issue
   12 directly, without a claim.
3. **Read.** [`/run-task`](../.claude/skills/run-task/SKILL.md) leads the remaining
   steps. First, [`factory task`](../src/software_factory/task.py) checks that the
   issue may start.
4. **Plan.** The [planner](../.claude/agents/planner.md) writes a short plan, which
   is posted on the issue. If something is unclear, it asks the owner instead. It can also
   pick [specialists](specialists.md), extra instructions for one narrow kind of work.
5. **Build.** The [builder](../.claude/agents/builder.md) writes code and tests on
   its own branch, such as `claude/factory-12`.
6. **Check.** `/run-task` runs the test command from
   [`factory.toml`](../factory.toml),
   [`factory changes`](../src/software_factory/changes.py) for protected files and
   [`factory secrets`](../src/software_factory/secrets.py) for passwords and keys.
   Then it pushes the branch.
7. **Review.** The [reviewer](../.claude/agents/reviewer.md) tries the result in a copy.
   It approves, or lists what to fix. Then
   [`factory unchanged`](../src/software_factory/review.py) makes sure that the work is
   still what was reviewed.
8. **Pull request.** `/run-task` opens it, and
   [GitHub repeats the checks](../.github/workflows/tests.yml).
9. **Merge.** The owner reads the pull request and decides. See the
   [merge rules](merge-rules.md).

## Why it works this way

**A separate reviewer.** A builder's explanation can make a mistake sound right. The
reviewer isn't given it, so it has to judge what the code does.

**Reviews in a copy.** The reviewer has to run commands to try the work, so it could also
change it. It gets a copy without a connection to GitHub. Afterwards, the work must still
be the exact commit that was copied. If it isn't, the review counts for nothing and the
task goes back to the owner. The tester of a whole app works in the same way.

**Lessons from mistakes.** When a review sends work back, the run log keeps the reasons,
each with a kind such as `missed-case` or `docs`. If the same mistake shows up in several
tasks, [`/learn-lessons`](../.claude/skills/learn-lessons/SKILL.md) suggests one short
lesson for `factory.toml`, which the builder reads before every task. There can be only
ten. A bad lesson does harm every time, so the owner decides on each one, and lessons
that don't help get taken out. The benchmark can't measure them, because its tasks start
from older versions of the project.

**The log branch as a lock.** The run log is a file on the `claude/factory-log`
branch. GitHub refuses a push that isn't based on the newest version. If two runs
claim at once, one is refused. It reads the log again, sees the other run and stops.
This needs no extra service. The lock covers the whole queue, not one task.

**Several tasks at once, in one run.** Separate runs could take the same task or work on a
broken main without knowing of each other. So one run builds up to three, each in its own
copy of the project, and the lock stays simple. `factory next --beside` hands out the
second and the third task. It is meant for tasks that change different files. Even then,
their pull requests start from the same `main` and usually change the README, so the ones
that are merged later can need a small fix.

**Two hours of silence.** A run that hits the usage limit is cut off and can't say so.
Claude can wake the same run after the limit's reset, and it then goes on with its task.
That has worked twice, on December 26 and 27, 2026. If a run doesn't come back, another one may
take over after two hours without a log entry. If the old run is still alive, its next
`factory record` fails, which tells it to stop. That happened on December 27: a builder measured
for more than two and a half hours, so its run was silent for too long. The next run took over its
three tasks, and the old run stopped and pushed nothing. Since then, a builder has the rule to
reply within an hour. A takeover from a run that was really cut off hasn't happened yet.

**Hours and limits.** A run can't see how much Claude usage is left. So
[`schedule.toml`](../schedule.toml) sets the working hours and a number of tasks per
night, which leaves usage for the owner. The last nights before the weekly reset can
have no limit, because usage left over at the reset is lost.

**Protected files.** Agents must not change the checks that judge them. The list is
in `factory.toml`. That file itself and a project's `.specialists` are always protected, even if
the list leaves them out. `factory changes` reads the list from the point where the branch left
main, so a branch can't loosen its own rules.

**Lighter models for small tasks.** The planner says if a task is small. If so, a
lighter model builds it, and the run's own model takes over when that goes wrong.
Planning and review always use the run's own model. A light model that fails can cost
more than it saves, so this still has to be measured.

**No automatic merges.** A person decides what goes in. For now, the owner lets
Claude merge finished work from the project's outline, outside the runs, once the tests
and the reviewer pass it. Agents act as the owner's
GitHub account, so GitHub can't tell their merges from the owner's. Requiring an
approval wouldn't help: nobody can approve their own pull request, so every merge
would be blocked.

## How the report counts time and first tries

`factory report` and `factory dashboard` work everything out from the run log. The log has the
time at which each step began, and not much more.

**Working time.** A step lasts until the next entry of the same task in the same run. "Other"
is the rest, such as getting started, publishing and the moment after a review sent work back.
The time between two runs doesn't count. If a run was cut off, nobody knows how long it still
worked after its last entry, so that isn't counted either.

**Waits.** A run that was stopped and goes on by itself writes `start` again for its task. The
time before that is a wait, and so is the time from `needs-owner` to the next `start`. Neither
is working time. The report has a line for each kind:

- "Runs that stopped" counts only the time in which the run worked on no task at all. Tasks that
  were stopped together are one stop, unless nothing happens for 5 minutes or more before the
  next one goes on.
- "Tasks waited for the owner" counts each task's whole wait, also while the run worked on
  another task. So the two lines can overlap. Don't add them up.

The log doesn't say why a run stopped. If a task goes on without a new `start`, its wait
stays in the working time.

**The average run.** Only runs that finished a task count, from their first entry to their
last. Tasks built side by side count once here. Time in which a run only waited is left out.

**First tries.** The log doesn't store an approval. If publishing or the pull request comes after
the first finished review, it approved the work, unless the task then went back to the owner. A
task counts for the model of its first build, also if a stronger model took over later. If the log
doesn't name that model, the report says "not known" and never guesses. With fewer than 10
tasks for a model, it says that this is too few to compare.

## Finding your way in the code

The program is in [`src/software_factory`](../src/software_factory), and uses only Python's
standard library.

- [`cli.py`](../src/software_factory/cli.py) reads what was typed, and
  [`commands.py`](../src/software_factory/commands.py) does what each command promises.
- Every other file has one job, and says in its first lines which one.
- To follow a task, read `queue.py` (which task is next), `runlog.py` (the log and the lock),
  `task.py` (may it start), `changes.py` and `secrets.py` (the two checks), and `review.py` (the
  copy for the reviewer).
- To follow the search for a model, read `experiment.py`, `training.py` and `comparison.py`.
- To follow the dashboard, read `report.py` (the numbers), `dashboard.py` (what the page says)
  and `dashboard_html.py` (how it looks).
- The [`tests`](../tests) have the names of the files or commands that they check.

## What is enforced and what is only asked

Checked by code. GitHub runs its own checks. The rest work only when the agent runs
the commands:

- **Which tasks may start.** The owner wrote the issue, and it has the `ready` label.
- **When the queue may work.** `factory next` checks for a pause, the hours, the
  nightly limit, other runs and a waiting undo. It skips a task after five unfinished attempts.
  The morning summary (`factory summary`) then lists the task under its own heading,
  "Given up after 5 attempts that were cut off", every day until the owner acts:
  type `/run-task` with its number, or split it into smaller tasks and close it.
  `/run-queue now` ignores the hours and the nightly limit.
- **Who may write to the log.** `factory record` refuses a run that was replaced.
- **How often the reviewer may send work back.** After the third time in a row, `factory record`
  refuses to build on, so the task goes to the owner. This counts only what is in the log. A task
  that you start by hand with `/run-task` isn't in it, so there it is only an instruction.
- **What reached `main`.** After a change there, GitHub looks if it came from a pull request that
  had passed the tests. If not, the commit gets a red mark. This finds a wrong push, but can't
  prevent one. [Merge rules](merge-rules.md) could.
- **What was reviewed.** `factory unchanged` fails if the work, or its branch on GitHub,
  is no longer the commit that the reviewer got.
- **What is in the change.** Tests, protected files and secrets are checked before
  work goes to review, and again by GitHub on the pull request. When a task has to
  stop, unfinished work may be pushed after only the secrets check. Without a pull
  request, GitHub doesn't check it either.

Only an instruction to an agent:

- Running these commands at all, and stopping when they say so.
- Recording each step and each answer of the reviewer, so that other runs can see it.
- Changing no files as planner, checker or reviewer. They have no editing tools, unless a
  general agent has to stand in for one, but they can run commands. A change by the reviewer or the tester gets found, but nothing
  stops them from looking for the original or using GitHub.
- Keeping the builder's explanation from the reviewer.
- Choosing the builder's model.
- Never merging, never spending money, and putting an app online only after the
  owner's yes.

The code checks have limits too:

- The secrets check knows common formats, not every secret. GitHub's copy runs
  after the push, when a secret may already be public.
- GitHub starts the checks for secrets and protected files from a
  [file of their own](../src/software_factory/guard.py), which is protected. The agents
  start them through `factory`, and a task may change that program. So GitHub's result is
  the one that counts.
- The tests run a branch's own code, which could tamper with the checks around it. So
  GitHub checks for secrets and protected files before it runs anything from the branch.
- The check of what reached `main` comes with `main` itself. So a push that takes it out isn't found,
  and neither is one with `[skip ci]` in its message, because GitHub then runs nothing.
- GitHub checks protected files only on branches that start with `claude/factory-`.
  It also runs the workflow file from the pull request, so a branch that changes that
  file could switch the check off. The owner has to watch for that.
- The [merge rules file](../.github/rulesets/main.json) does nothing until the owner
  imports it in GitHub's settings, which only helps in a public repo or with a paid plan.
