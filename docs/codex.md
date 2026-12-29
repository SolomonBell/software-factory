# Use Codex for one factory role

The installed Python package can send a task to Codex CLI using the same planner,
builder and reviewer instructions and specialist files as the Claude workflow.
This optional adapter leaves Claude skills and the queue unchanged. It does not
schedule itself or publish changes. It has been tested with offline CLI fixtures.
A real authenticated turn and model comparison are still pending.

## Preview without a model

Install the factory from a trusted checkout. In a project with factory.toml, try

```sh
echo "Plan a test for empty input" | python -m software_factory.codex planner
```

The default prints a JSON preview. Keep it private because it includes the task,
local skill paths and project instructions. Preview needs Git but no Codex login.

## Run one role deliberately

Live execution consumes allowance. First verify your authenticated CLI, billing
preferences and trusted integrations. Use a disposable, clean checkout with no
credentials in the project. Run from its root. Use a separately installed factory
and Python isolated mode when processing project files. Review the preview first.

1. Send an approved task on stdin to planner. The planner reads the checkout.
2. Pass the approved plan and task to builder in a separate codex/ branch.
   Inspect the resulting diff and test it. The owner controls commits.
3. After committing, provide the original task, branch and base reference to
   reviewer in a separate clean review copy. Keep the builder's answer separate.

For example, the following invokes a live builder only when explicitly requested.

```sh
python -I -m software_factory.codex builder --specialist test-writer --execute < ../task.txt
```

The builder uses workspace-write. Planner and reviewer use read-only mode.
Some checks require writes and must then run independently in a disposable test
environment. A successful turn means the CLI returned a complete message.
Check the message for unresolved work and verify the diff, tests, protected
paths and secret checks before creating any pull request.

Use --timeout in seconds to lower the 55-minute limit. An interrupted worker
can leave local changes. Inspect them before retrying. The adapter checks
branch, HEAD, staged files, working tree edits and visible untracked files after a
completed turn. It leaves the index intact for inspection. It cannot roll back
side effects or detect all ignored files. Use only trusted projects.

The result includes the final message and combined input and output token counts
when reported. Missing counts stay null. Keep the original output private.
The adapter drops intermediate command output from the returned JSON.
See the [Codex CLI guide](https://developers.openai.com/codex/noninteractive/).
