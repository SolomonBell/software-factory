# When a queue worker disappears

A task branch exists on GitHub, the last recorded step is `build`, and the worker
has gone silent. Can another worker safely finish the task? The hard part is
distinguishing a lost worker from a slow one, then establishing which effects
actually reached the remote.

## Where the evidence lives

| Question | Evidence | Limit |
| --- | --- | --- |
| Who can continue? | The latest run in the shared Git log, its activity time and any stop event | A heartbeat shows the supervisor is running. It cannot prove forward progress. |
| What survived? | The remote task branch and its commit ID | A logged build step records a start. Local edits might be lost. |
| Was a PR already created? | Fresh open PR data matching the repository, branch, target and publication history | An open PR does not establish approval, passing tests or a merge. |
| Can a replacement write? | A new claim that survives a competing log update | A separate GitHub action and a log entry cannot commit atomically. |

[PR #252](https://github.com/SolomonBell/software-factory/pull/252) added bounded
supervision. A supervised worker renews its claim every three minutes. Fifteen
minutes of silence lets another eligible run take over. Ordinary hosted runs keep
the two-hour window because they lack the local watchdog. A shorter timeout would
also increase the risk of replacing a healthy builder during a long operation.

The queue rechecks ownership after a competing log write. On takeover a replacement
uses remote evidence, repeats verification and reconciles a missing publication
receipt when the PR matches. An expired supervised worker cannot append a new
task result. External actions still require checking the destination before retrying.

## Walk through it offline

From a trusted development checkout on macOS or Linux with Git and the
[development dependencies](using-it.md#working-on-the-factory-itself) installed, run

```sh
python -m software_factory.replay > demo.html
pytest -q tests/test_recovery.py -k "foreground_command_crashes or racing_takeovers or expired_claim"
```

Open demo.html locally. Task 3 crosses a restart. The dashboard history is synthetic.
The tests use a real temporary Git remote and processes. The worker logic is
scripted. No provider, cloud account or actual pull request is involved.

To inspect each extension, use the linked PR revision or a checkout that includes it.

| Change | What to verify |
| --- | --- |
| [#258](https://github.com/SolomonBell/software-factory/pull/258) | Run `factory specialists reliability-engineer --for reviewer` and identify the check for a former worker that resumes late. |
| [#259](https://github.com/SolomonBell/software-factory/pull/259) | Run `python tools/score_choices.py` for public synthetic prompts. No live agent score is implied. |
| [#260](https://github.com/SolomonBell/software-factory/pull/260) | Inspect the queue snapshot alongside the individual task history. A claim can expire before the task has a result. |
| [#261](https://github.com/SolomonBell/software-factory/pull/261) | Run the tests above with `-s`. Compare an exact commit recovered in a fresh clone with a missing branch that requires owner help. |

## What the numbers support

The [historical report](status.md) covers 77 logged tasks leading to merged PRs
with a median recorded working time of 21 minutes. Those tasks predate these
recovery changes. They describe prior activity and cannot establish time saved
by supervision or quality gains from new specialist instructions.

A future [paired evaluation](paired.md) could start identical tasks at the same
revision with and without supervision. Interrupt both arms at matched points.
Count independently verified completions, duplicate effects, time to recovery
and owner interventions. Include failures and separate usage deferrals from
crashes. Live provider tests require owner authorization.

## Hand off unfinished work

Use the [existing issue queue](https://github.com/SolomonBell/software-factory/issues?q=is%3Aissue%20is%3Aopen%20sort%3Acreated-asc).
Check the issue for a linked PR, its latest commit, CI and any active worker before
starting. Resume the existing branch when appropriate. Keep the `ready` label off
while a separate worker owns the issue. Only the owner enables hosted processing.
Follow the [recovery guide](recovery.md) when a claim or remote effect is unclear.

## Verify the demo before a walkthrough

From a trusted checkout with Git and the factory installed in an active virtual
environment, run this command from the repository root.

```sh
python -I tools/check_demo.py
```

Expect exit code zero and one line beginning with **Passed offline**. The check
creates a temporary Git repository with no remote. It verifies three synthetic
task histories, previews the Codex planner without executing a model and checks
a simulated two-task comparison with one win and one tie. It removes the
temporary files and keeps the prompt and raw subprocess output private.
A failed check returns a nonzero exit code and names the stage. Verify the
installation and Git availability before repeating it. This demonstration
checks the workflow only. It measures no live model performance.

## Repeat the demo on local Python versions

Use a trusted local wheel from the [release checklist](release-review.md).
On macOS or Linux the controlling Python needs pip with the `--python`
option. Each target needs Python 3.11 or later with the venv module.
Git must be on PATH. List the installed interpreters you want to check.

```sh
python -I tools/check_demo_versions.py "$out"/*.whl python3.12 python3.13
```

The command installs the same wheel into a separate temporary environment
for each interpreter, with package indexes and dependency downloads disabled.
It removes those environments on success and failure. The original wheel
stays with its owner. A missing interpreter or failed demo makes the command
exit nonzero even if other versions pass. A missing wheel or Git stops the
check before installation.

On December 28, 2026 the offline walkthrough passed locally on Linux with
Python 3.12.16 and 3.13.5. This check did not cover 3.11, other platforms
or live provider access.
