# Private release review

This is an owner checklist for a candidate build. No publication, deployment,
permissions change or license change is part of this process.

## Before accepting a change

1. Review the exact source revision and test results. Check the current main
   branch together with the proposed change in a disposable checkout.
2. Check the claims about the workflow against the diff. In particular, the
   planner, builder and reviewer are separate roles. A reviewer verdict does
   not authorize a merge.
3. Run the existing project checks. From a clean trusted checkout with the
   project and its development dependencies installed, run

```sh
ruff check .
pytest
factory check
```

4. Build a fresh wheel from the intended source tree. Use Python 3.11 or later,
   pip, setuptools 77 or later and wheel already installed. Use an empty output
   directory outside the checkout. In a POSIX shell run

```sh
out=$(mktemp -d)
python -m pip wheel --no-index --no-deps --no-build-isolation . -w "$out"
python tools/check_release.py "$out"/*.whl
```

Run this only on your own trusted wheel. The tool compares the packaged Python
modules, agent definitions, skills, specialist files, checks and issue forms with
the source tree. It rejects unexpected files before installation, allowing
only the known packaging metadata alongside those resources. This checks file
names and expected resource bytes. It does not authenticate metadata or prove
a wheel is safe. If an old module remains in a build directory, rebuild from
a clean checkout and review the new artifact.

The check installs the local wheel in a temporary environment without
downloading dependencies. It then creates a throwaway Git repository, models
a local origin/main reference, installs the factory, runs check and doctor,
repeats the update and removes the installation. A user-owned marker must survive.
A failing command or changed resource stops the check. Save the returned filename,
digest, file count and lifecycle result with the candidate commit. The digest
identifies the tested file: the check verifies and installs the same temporary
copy under the original wheel filename. A later build at the original path is
not covered by this result. The check fails if the staged copy changes during
verification or the lifecycle. A fresh build can have a different digest.

The existing GitHub Actions tests also build a fresh wheel and run this check.\nThe build uses standard CI packaging dependencies; the disposable installation\nand lifecycle do not fetch dependencies or invoke a provider. A passing run\nis Linux evidence for that tested Python version, not a published release.\n\n5. Repeat on supported Python versions and an owner's target OS before claiming
   compatibility there. Record any skipped tests and the tools they require.
6. Check the existing proprietary license, third-party notices and examples
   before any decision about distributing the project. Keep real logs, project
   settings, prompts, internal paths and reviewer feedback private.

## Seven changes to review

Review the changes separately. Each was proposed against the same baseline.
After accepting earlier changes, recheck each remaining one against the new base.

| Order | Change | Evidence to inspect |
| --- | --- | --- |
| 1 | [Benchmark accounting](https://github.com/SolomonBell/software-factory/pull/245) | Missing-history regression and invalid trial counts |
| 2 | [Task ownership](https://github.com/SolomonBell/software-factory/pull/246) | Late publication refused while a sibling continues |
| 3 | [Independent grading](https://github.com/SolomonBell/software-factory/pull/247) | Timeout and successful retry, contradictory report handling |
| 4 | [Paired experiments](https://github.com/SolomonBell/software-factory/pull/248) | Seeded plan, trial validation and equal task weighting |
| 5 | [Codex role adapter](https://github.com/SolomonBell/software-factory/pull/249) | Model-free preview, fake CLI test, sandbox and scope rules |
| 6 | [Offline dashboard](https://github.com/SolomonBell/software-factory/pull/250) | Three synthetic task states and sanitized timeline |
| 7 | This release check | Clean wheel installation and removal plus the evidence notes below |

## Evidence for an interview

**Solomon's contribution.** Solomon set the product goal, selected the operating
limits, chose the specialist approach and specified what needs owner approval.
Claude wrote most of the original code and documentation. Codex prepared these
follow-up changes. Explain the decisions you made and demonstrate how you checked
their effects. Keep generated work and personal implementation claims distinct.

**A defensible resume bullet**

- Defined the workflow and operating policies for a Python and Claude Code
  factory that delivered merged pull requests for 77 logged tasks in its own
  repository across 13 completing runs, with a median recorded working time
  of 21 minutes per task.

**Where the numbers come from.** The
[December 27 project snapshot](status.md#the-numbers-so-far) and the
[log at d00882f](https://github.com/SolomonBell/software-factory/blob/d00882f5ce924a536409385b48c7f9cd4c865fe9/log.jsonl)
cover a short period of mostly small, clearly defined work. Filter the log to
the home project before grouping by task number. There were 79 pull-request
events. Tasks 60 and 147 appear twice, leaving 77 distinct tasks. Each had
a matching merged PR on a claude/factory-N branch. Three earlier tasks
predate this log, accounting for the README's 80. The median uses the report's
working-time calculation. Overlapping runs, retries and excluded waits mean
it cannot be interpreted as developer hours saved. The 57 inferred first-review
approvals are based on event sequences, not direct reviewer votes.

**Show an engineering tradeoff.** Git gave the original project a shared event
log without another service. A [long-running measurement](decisions.md#a-slow-builder-was-taken-for-a-dead-run)
led to duplicate work. Demonstrate how the ownership check rejects a stale
writer after takeover. Explain why this alone cannot distinguish a healthy
silent worker from one that has died. Show a failed test and the corrected
behavior. Use synthetic data for the demo.

**Unverified work.** Keep the following separate from release claims.

- An authenticated Codex turn, a live Claude comparison after explicit
  authorization and a fresh paired evaluation on human-written tasks.
- End-to-end recovery after a real usage interruption with concurrent workers,
  including whether a healthy long build avoids unnecessary takeover.
- A fresh installation by another developer, cross-platform checks, screen
  reader testing and a mobile browser walkthrough.
- A combined post-merge CI result, live rollback and deployment validation.
  Neither a release nor a production rollout is authorized by this checklist.

For an offline demonstration, follow the [queue recovery case study](engineering-case-study.md).

