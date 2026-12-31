# Software Factory

Software Factory turns a GitHub issue into a tested pull request. A planner proposes the
change, a builder works on a branch, and a separate reviewer checks the result against
the original request. Python coordinates claims, checks and reporting. The owner decides
what can merge.

**Python 3.11+ · Git · GitHub Actions · Claude Code · optional Codex CLI**

[Try the offline demo](#try-the-offline-demo) · [Follow a real task](docs/status.md#one-real-task-step-by-step) · [Recover interrupted work](docs/recovery.md) · [Inspect the evidence](docs/release-review.md)

## What works today

On this repository, **77 distinct logged tasks led to merged pull requests** across
13 runs that completed work. The median recorded working time was **21 minutes per task**.
These are the December 27, 2026 results for mostly small, clearly specified issues.
Three earlier tasks predate the log. Parallel tasks can overlap, and working time
excludes some waits. These figures measure activity on this project.

| Question | Evidence |
| --- | --- |
| Did the first review pass? | The event sequence suggests 57 of 77 did. A publish event can also mean a comment, so this is an estimate. |
| Can the factory solve unfamiliar work? | It solved 5 of 6 harder historical tasks. A comparison on fresh human-written tasks remains open. |
| Can it build an app? | Two Claude-generated ideas produced two versions of [TestIdea](https://testidea.vercel.app), a demonstration semester planner. |
| Can a worker recover after interruption? | Local tests cover process death, a lost log entry after PR creation, stale workers and concurrent takeover. Live supervised recovery still needs a field trial. |

[Full results and limitations](docs/status.md) · [Benchmark design](docs/benchmark.md) · [Engineering decisions and failures](docs/decisions.md)

## Open the local console

From the repository root, run the following with Python 3.11 or newer.

```sh
python3 tools/console/dashboard.py
```

The console opens on localhost. Inspect the queue, trace a task through review,
and open the corresponding GitHub issue or pull request for any changes.
Use `--demo` to try the controls offline with simulated data.
See [console instructions](tools/console/README.md) for setup and data sources.

## Try the offline demo

With permission to use the project, start in a trusted clone on macOS or Linux.
The core Python package uses only the standard library. The development install adds
pytest and Ruff. See [setup instructions](docs/using-it.md#working-on-the-factory-itself)
for other environments.

```sh
git clone https://github.com/SolomonBell/software-factory
cd software-factory
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
python -m software_factory.replay > demo.html
```

Open `demo.html` in a browser. Expand **Explore task histories** below the Tasks table.
Follow task 1 through a failed review and repair, task 2 back to its owner, and task 3
across a restart. The demo uses synthetic events and needs no account, network connection
or model after installation.

<img src="docs/images/dashboard.png" width="740" alt="Historical dashboard showing task counts, first-review estimates, daily activity and time by stage">

*Historical project dashboard. The [offline replay](docs/replay.md) uses three simulated tasks.*

## How a task moves through the factory

```mermaid
flowchart TD
    issue["Owner marks an issue ready"] --> claim["Queue claims the task"]
    claim --> plan["Planner defines the change"]
    plan --> build["Builder works in an isolated checkout"]
    build --> check["Tests and repository checks"]
    check --> review["Reviewer checks a separate copy"]
    review -->|Repair| build
    review -->|Approved| pr["Open a pull request"]
    plan -->|Unclear scope| owner["Return to the owner"]
    review -->|Repair limit| owner
```

1. **Claim.** The queue checks owner labels, pauses, project priorities, hours and nightly
   limits. The shared Git log records who owns a task.
2. **Plan.** The planner identifies files and acceptance criteria. It may select up to two
   of the [37 specialists](docs/specialists.md#the-list). Each gives the builder instructions and
   the reviewer separate checks.
3. **Build.** Up to three compatible tasks can run in separate worktrees. The coordinator
   checks the actual changed files, runs project tests and checks protected paths and secrets.
4. **Review.** A reviewer sees the issue and a copy of the change. The coordinator checks
   that the reviewed commit still matches the branch. A task that needs more than two
   rounds of repairs goes back to the owner.
5. **Deliver.** The coordinator opens a PR. GitHub runs CI. Merging and deployment are
   separate decisions. See [merge rules](docs/merge-rules.md) and [owner controls](docs/using-it.md#what-still-needs-the-owners-yes).

For a larger request, [idea mode](docs/ideas.md) splits a plan into steps. A separate
tester evaluates user stories withheld from the builder. See the [example projects](examples/README.md).

## Recovery after a crash

A later queue invocation reads the Git log and checks GitHub for the issue, branch
and PR. It can continue from pushed work and reconcile a PR whose final log entry
was lost. Work confined to a discarded machine may have to be rebuilt.

The optional **local supervisor** restarts a foreground queue command after a crash.
It renews a claim every three minutes and allows another invocation to take over
after 15 minutes without activity. Unsupervised hosted runs retain the two-hour
fallback. A scheduled invocation is still needed if the entire host goes offline.

Read [the recovery guide](docs/recovery.md) before enabling the supervisor. It covers
retry limits, usage interruptions, the separate hosted workflow and a local crash test.

## Claude and Codex

| Entry point | Purpose | Requirements |
| --- | --- | --- |
| `/run-task 12` | Work on one approved GitHub issue | Claude Code and configured repository access |
| `/run-queue` | Select and process eligible tasks | Claude Code, GitHub access and [scheduling](docs/schedule.md) |
| `python -m software_factory.codex planner` | Preview one role with a task on stdin | Local factory project with Git and factory.toml |
| `python -m software_factory.paired` | Plan and score a matched comparison | A study specification and observations for scoring |

The [Codex adapter](docs/codex.md) supports planner, builder and reviewer roles.
It previews by default. Live execution requires `--execute` and an authenticated
CLI. It leaves commits to the owner. It does not replace the Claude queue or
automatically switch providers when one reaches its usage limit.

## Verify and operate

```sh
factory check
ruff check .
pytest
```

These commands check configuration, lint the project and run its tests.
With GitHub access, `factory report` reads the run log. Keep real reports private.
The [paired evaluation guide](docs/paired.md) shows how to compare systems on the
same tasks and account for failed attempts. The example uses simulated data.

| Goal | Guide |
| --- | --- |
| Set up a project | [Installation](docs/install.md) · [Multiple projects](docs/projects.md) |
| Run or pause work | [Daily use](docs/using-it.md) · [Commands](docs/commands.md) · [Schedule](docs/schedule.md) |
| Understand the implementation | [Architecture](docs/how-it-works.md) · [Source](src/software_factory) |
| Customize the factory | [Specialist instructions](docs/your-specialists.md) · [ML experiments](docs/experiments.md) |
| Prepare a release | [Private release checklist](docs/release-review.md) · [App launch](docs/launch.md) |

## Ownership and limits

Solomon Bell conceived the project, chose its goals and defined the operating
policies and approval boundaries. Claude wrote most of the original implementation
and guides. Codex contributed follow-up changes to recovery, evaluation, packaging,
the role adapter, the dashboard and documentation.

Agents can miss errors. The [control inventory](docs/how-it-works.md#what-is-enforced-and-what-is-only-asked)
distinguishes enforced checks from instructions. Live model runs can consume account
allowance. Keep paid overages disabled and check your provider settings before scheduling work.

This project is proprietary. See the [license](LICENSE) for restrictions on use,
modification and distribution.
