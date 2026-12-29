# How it works

One GitHub issue goes in, and a tested and reviewed pull request comes out.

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
   [run log](../src/software_factory/runlog.py). Typing `/run-task 12` skips this step.
3. **Read.** [`/run-task`](../.claude/skills/run-task/SKILL.md) leads the remaining
   steps. First, [`factory task`](../src/software_factory/task.py) checks that the
   issue may start.
4. **Plan.** The [planner](../.claude/agents/planner.md) posts a short plan on the issue, or asks the
   owner if something is unclear. It can also pick [specialists](specialists.md), extra instructions for
   one narrow kind of work.
5. **Build.** The [builder](../.claude/agents/builder.md) writes code and tests on
   its own branch, such as `claude/factory-12`.
6. **Check.** `/run-task` runs the test command from [`factory.toml`](../factory.toml),
   [`factory changes`](../src/software_factory/changes.py) for protected files and
   [`factory secrets`](../src/software_factory/secrets.py) for passwords and keys.
7. **Review.** The [reviewer](../.claude/agents/reviewer.md) tries the result in a copy, and approves or
   lists what to fix. Then [`factory unchanged`](../src/software_factory/review.py) makes sure that the
   work is still what was reviewed.
8. **Pull request.** `/run-task` opens it, and
   [GitHub repeats the checks](../.github/workflows/tests.yml).
9. **Merge.** The owner decides, or [Claude for now](using-it.md#what-still-needs-the-owners-yes).

## The parts

**The agents** are instructions for Claude, one file each. Every agent starts fresh and gets only what
it needs. Besides the three above, there are:

| Agent | What it does |
| --- | --- |
| [Idea planner](../.claude/agents/idea-planner.md) | Turns an idea for an app into build steps |
| [Tester](../.claude/agents/tester.md) | Uses a finished app like a visitor would |
| Checkers for [security](../.claude/agents/security-checker.md), [docs](../.claude/agents/docs-checker.md), [tests](../.claude/agents/test-checker.md) and [packages](../.claude/agents/package-checker.md) | Each looks for one kind of problem |
| [Idea finder](../.claude/agents/idea-finder.md) | Suggests the next useful task |

**The skills** are step-by-step recipes that connect the agents. You type them in Claude Code:

| Skill | What it does |
| --- | --- |
| [`/run-task 12`](../.claude/skills/run-task/SKILL.md) | Builds issue 12, from plan to pull request |
| [`/run-queue`](../.claude/skills/run-queue/SKILL.md) | Builds every ready issue, up to three at a time |
| [`/run-idea`](../.claude/skills/run-idea/SKILL.md) | Builds a small app from an issue with the label `idea` |
| [`/find-work`](../.claude/skills/find-work/SKILL.md) | Lets the checkers and the idea finder look, and suggests up to five tasks |
| [`/take-pictures`](../.claude/skills/take-pictures/SKILL.md) | Takes pictures of a visible change, in the sizes of a phone and a computer |
| [`/undo-change`](../.claude/skills/undo-change/SKILL.md) | Finds the change that broke something and suggests taking it out |
| [`/launch-app`](../.claude/skills/launch-app/SKILL.md) | Puts a finished web app online after your yes |
| [`/run-experiments`](../.claude/skills/run-experiments/SKILL.md) | Plans and runs a search for the best machine learning model |
| [`/run-benchmark`](../.claude/skills/run-benchmark/SKILL.md) | Scores the factory on six of its own old tasks |
| [`/learn-lessons`](../.claude/skills/learn-lessons/SKILL.md) | Suggests a lesson for the builder from what reviews found |
| [`/improve-factory`](../.claude/skills/improve-factory/SKILL.md) | Adds something to the builder's instructions, and suggests it only if the builder's first try gets clearly better |

**The `factory` program** is ordinary Python code. It makes the decisions that shouldn't depend on an
agent reading its instructions well. [Commands](commands.md) explains how to use it.

**The [schedule](schedule.md)** is a Claude scheduled task that starts `/run-queue`.

**The run log** remembers what every run did. It is a file on its own branch, `claude/factory-log`.

## Why it works this way

[Decisions and failures](decisions.md) says what else was possible, and what each choice costs. These are
the details.

**Reviews in a copy.** The reviewer has to run commands, so it could also change the work. It gets a copy
without a connection to GitHub. Afterwards, the work must still be the exact commit that was copied, or
the review counts for nothing. The tester of a whole app works in the same way.

**Lessons from mistakes.** When a review sends work back, the run log keeps the reasons. If the same
mistake shows up in several tasks, `/learn-lessons` suggests one short lesson for `factory.toml`, which
the builder reads before every task. There can be only ten, and the owner decides on each one, because a
bad lesson does harm every time. The benchmark can't measure them, because its tasks start from older
versions of the project.

**Several tasks at once.** Each one is built in its own copy of the project. Their pull
requests start from the same `main` and usually change the README, so the ones that are merged later can
need a small fix.

**Hosted runs and two hours of silence.** A run that hits the usage limit is cut off and can't say so. Claude can wake
the same run after the limit's reset. That has worked twice, on December 26 and 27, 2026. No finished
work was lost, but two reviews had to start again. If a run doesn't come back, another one may take over
after two hours without a log entry. If the old run is still alive, its next `factory record` fails,
which tells it to stop. So far, that has happened only with [a run that was
slow](decisions.md#a-slow-builder-was-taken-for-a-dead-run), and not with one that was really cut off.

**Supervised local runs.** The [optional supervisor](recovery.md) starts each
foreground command in its own process group. It renews a 15-minute claim every
three minutes. On a crash it checks the log, stops remaining children and retries
unfinished work within a budget. The queue can repair a missing PR receipt after
a crash between publication and logging.

**Hours and limits.** A run can't see how much Claude usage is left. So the schedule sets hours and a
number of tasks per night, which leaves usage for the owner. The last nights before the weekly reset can
have no limit, because usage left over at the reset is lost.

**Protected files.** Agents must not change the checks that judge them. The list is in `factory.toml`.
`factory changes` reads it from the point where the branch left main, so a branch can't loosen its own
rules.

## How the report counts time and first tries

`factory report` and `factory dashboard` work everything out from the run log, which has the time at
which each step began.

- **Working time:** a step lasts until the next entry of the same task in the same run. "Other" is the
  rest, such as getting started and publishing. The time between two runs doesn't count, and neither
  does the time after the last entry of a run that was cut off.
- **Waits:** a run that goes on by itself after a stop writes `start` again. The time before that isn't
  working time, and neither is the time from `needs-owner` to the next `start`. If a task goes on
  without a new `start`, its wait is counted as work.
- **Two kinds of waits:** "Runs that stopped" is the time in which the run worked on no task at all.
  "Tasks waited for the owner" is each task's whole wait. The two can overlap, so don't add them up.
- **The average run:** from the first entry to the last, without waits, for runs that finished a task.
- **First tries:** the log doesn't store an approval. If publishing comes after the first finished
  review, it approved the work, unless the task went back to the owner. A task counts for the model of
  its first build, also if a stronger one took over.
- **With and without a specialist:** a task counts by its first build, whatever later builds had. A task
  without a build isn't counted. The log doesn't say when it began to keep the names of specialists. So
  tasks first built before the first build with a specialist, in any project and at any time, are left
  out, also with `--project` or `--days`. The usual working time is the middle one (the median) of the
  tasks with a pull request, because a few very long tasks would pull an average up.

## Finding your way in the code

The program is in [`src/software_factory`](../src/software_factory), and uses only Python's
standard library.

- [`cli.py`](../src/software_factory/cli.py) reads what was typed, and
  [`commands.py`](../src/software_factory/commands.py) does what each command promises.
- Every other file has one job, and says in its first lines which one.
- **A task:** `queue.py` (which one is next), `runlog.py` (the log and the lock), `task.py` (may it
  start), `changes.py` and `secrets.py` (the two checks), and `review.py` (the copy for the reviewer).
- **The search for a model:** `experiment.py`, `training.py` and `comparison.py`.
- **The dashboard:** `report.py` (the numbers), `dashboard.py` (what the page says) and
  `dashboard_html.py` (how it looks).
- The [`tests`](../tests) have the names of the files or commands that they check.

## What is enforced and what is only asked

Checked by code. GitHub runs its own checks. The rest work only when the agent runs the commands:

- **Which tasks may start.** The owner wrote the issue, and it has the `ready` label.
- **When the queue may work.** `factory next` checks for a pause, the hours, the
  nightly limit, other runs and a waiting undo. It skips a task after five unfinished attempts.
  `/run-queue now` ignores the hours and the nightly limit.
- **Who may write to the log.** `factory record` refuses a run that was replaced.
- **How often the reviewer may send work back.** After the third time in a row, `factory record`
  refuses to build on, so the task goes to the owner. A task that you start by hand with `/run-task`
  isn't in the log, so there it is only an instruction.
- **What was reviewed.** `factory unchanged` fails if the work, or its branch on GitHub,
  is no longer the commit that the reviewer got.
- **What is in the change.** Tests, protected files and secrets are checked before review, and again by
  GitHub on the pull request. Unfinished work may be pushed after only the secrets check. Without a pull
  request, GitHub doesn't check it either.
- **What reached `main`.** If a change there didn't come from a pull request that had passed the tests,
  its commit gets a red mark on GitHub. This finds a wrong push, but can't prevent one. [Merge
  rules](merge-rules.md) could.

Only an instruction to an agent:

- Running these commands at all, stopping when they say so, and recording each step.
- Changing no files, for every agent but the builder. They have no editing tools, unless a general
  agent has to stand in for one, but they can run commands. A change by the reviewer or the tester
  gets found, but nothing stops them from looking for the original or using GitHub.
- Keeping the builder's explanation from the reviewer, and choosing the builder's model.
- Never merging, never spending money, and putting an app online only after the owner's yes.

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
