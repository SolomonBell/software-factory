# Recover an interrupted queue

The durable checkpoints are the task issue, pushed branch, open pull request and
`claude/factory-log` in the home repository. The log records the last step **started**.
A replacement must verify the branch and repeat checks before trusting a result.
The supervisor controls a process. It cannot restore a conversation or unsaved edits.

## Pick the right mode

| Mode | What restarts the work? | When can a replacement claim it? |
| --- | --- | --- |
| Hosted Claude routine | The next [scheduled run](schedule.md) | After a stop or two hours without activity |
| Supervised foreground command on macOS or Linux | The local supervisor retries a failed command with a fresh run ID | After the old process group is stopped and its claim released, or after 15 minutes of silence |
| Host or network outage | The next available scheduled invocation | Once the applicable claim expires and Git is reachable |

Merging this change does not install a background service or edit a provider schedule.
A machine must be awake to run a local command. A hosted routine can use the
updated queue instructions without the local supervisor.

## Test locally without a model

From the development checkout with the virtual environment active, run

```sh
pytest -q tests/test_recovery.py
```

The tests use a temporary bare Git repository as the remote. One worker pushes
a branch and exits abruptly. Its replacement receives the earlier build step,
finds the remote branch, checks it and records a simulated PR result.
Other tests cover stalled children, competing claimants, fresh pauses, missing
publication receipts and a simulated 150-minute build. No real PR or model is
required. An actual provider cutoff under supervision remains unverified.

## Supervise a local coordinator

Use a trusted, non-editable installation of the factory in an isolated environment.
Run the supervisor from the home checkout with a valid schedule and Git origin.
First confirm that the foreground command works by itself. It must preserve the
environment, use the same installed factory, fetch fresh GitHub lists and call
`factory next` or `factory next --projects` on every invocation. Do not wrap a
standalone builder, a remote job submission or a command that detaches its work.

For example, with an already configured local Claude Code CLI that has permission
to run the queue, the following starts a **live** session and can consume allowance.

```sh
python -I -m software_factory.recovery --retries 2 --seconds 10800 -- claude -p "/run-queue"
```

Keep usage overages disabled. The wrapper executes the argument list directly.
It passes a fresh `FACTORY_SUPERVISED_RUN` to each attempt. The first queue call
takes that identity automatically. Later calls use the returned run ID. The
normal queue still decides which work is eligible. Supervised claims reject
`--now`. The supervisor does not grant CLI permissions or schedule future work.

- A taskless heartbeat renews ownership every three minutes while the foreground
  command runs. It adds no fake build, review or task to the dashboard.
- The default cap is three hours **per invocation**, including healthy work.
  Shorten it with `--seconds`. A hung child cannot keep the claim forever.
- A crash with unfinished work triggers at most two retries by default, after
  30 and 60 seconds. The allowed range is zero through four retries. The queue
  still skips a task after five failed claims. Each restart rechecks working hours.
- An explicit stop, a completed task list or an exit before claiming work ends
  the attempt without a retry. A launcher that knows its usage is exhausted can
  return exit status 75 to defer immediately. Generic failures are bounded by the
  retry policy. The supervisor cannot infer a provider's reset time.
- Killing the supervisor itself may leave children behind. A stale supervised
  worker cannot renew an expired claim or record publication after takeover.
  GitHub writes are separate operations from log writes. Never assume an external
  action happened exactly once. On uncertainty, inspect the actual remote state.

## Match remote evidence before retrying

| Interruption | Next action |
| --- | --- |
| Plan posted, builder lost | Reuse the confirmed plan and start from the latest remote task branch. |
| Code pushed, review incomplete | Check out the saved tip, rerun tests and repeat independent review. |
| PR created before the log was updated | A fresh queue call recognizes an open, non-draft, same-repository PR from the exact task branch into main after a logged publish. It records the missing result once. |
| Reviewer requested changes | Preserve the repair count. Resume only the outstanding work. |
| Missing credentials, uncertain publication, or exhausted retries | Inspect the remote branch, issue and PR. Keep the work paused if ownership is unclear. |

Use `factory history 7` with the actual task number and `factory report` to
inspect progress. An unsupervised coordinator can send a manual heartbeat with
`python -I -m software_factory.recovery --pulse RUN` after verifying progress.
Never run a separate timer that can keep a dead worker alive.

## Disable supervision

Stop the wrapper and return to the ordinary scheduled queue. Wait for the old
claim to expire if it did not release cleanly. Do not rewrite the log, discard
unfamiliar worktrees or force-push task branches. The existing schedule, pause
issues and owner approvals remain in effect.

## Run a crash drill

With Git and the development install on macOS or Linux, run this from the checkout.

```sh
pytest -q -s tests/test_recovery.py -k foreground_command_crashes
```

The first worker commits a file on a temporary branch, pushes it to a local bare
repository, switches away from the work and receives SIGKILL. The supervisor's
retry delay is replaced by a test hook that reads the pushed commit ID. The
replacement clones the branch into an empty directory and checks the file.
The test compares the exact commit IDs and requires one simulated PR event.

In the second case the hook removes the branch on the disposable remote.
The replacement requests owner help and records zero PRs. Both cases should pass.
The fresh clone is removed immediately. Pytest manages the temporary repositories.
Repeat the command to run against new repositories. The worker and its publication
decision are scripted. The Git operations, process death and supervisor are real.

## Validate the GitHub snapshot

Before a fresh `factory next` can recover missing receipts, the command checks
open PR records and matches the base repository to its configured project,
including the home project. Supply complete REST records for open issues,
including their titles and states. Fetch both lists again if pages disagree about
an issue or numbered PR, if the issue list and PR list disagree about draft
status, or if a PR is closed, malformed or misrouted. Numbers are local to
each project. Keep PR numbers in the snapshot so duplicate checks can run.
A home pause prevents all repairs. A paused secondary project stays out of
the current selection.
The command cannot detect an old snapshot that still looks open, so fetch
fresh lists on every attempt. Library callers of the lower-level claim functions
must supply validated inputs themselves.
