# Software factory

You write a task as a GitHub issue. Claude agents plan it, build it, test it and
review it. You approve the merge. It is designed to run overnight on Claude
subscription capacity that would otherwise go unused.

```mermaid
flowchart LR
    queue["Task queue<br/>you write an issue"] --> planner[Planner]
    guard["Usage guard<br/>quiet hours, run cap"] --> planner
    planner --> builder[Builder]
    builder --> tests[Automated tests]
    tests -- fail --> builder
    tests -- pass --> reviewer[Reviewer]
    reviewer -- changes needed --> builder
    reviewer -- looks good --> merge["Merge<br/>you approve it"]
    merge --> log[Run log]
```

## Status

| Phase | What it adds | State |
| --- | --- | --- |
| 1. Foundation | Task form, project settings file, automated tests, merge rules | In progress |
| 2. One supervised task | Planner, builder and reviewer, run while watched | Not started |
| 3. Overnight runs | Schedule, usage guard, run log | Not started |
| 4. Proof | Dashboard, morning summary, quality benchmark | Not started |
| 5. Second project | The factory ships a feature in another app | Not started |

No agents run yet. Everything in the diagram except the task queue and the
automated tests is still to be built.

## Connecting a project

Each project the factory works on has a `factory.toml` in its root. It tells the
agents how to test the project and what to leave alone.

```toml
[project]
name = "my-app"
priority = 1                  # lower numbers go first

[commands]
setup = "npm ci"              # optional
test = "npm test"

[rules]
protected_paths = [".github/**", "secrets/**"]
style = "Follow the existing code. Keep functions short."
```

Check the file, and see whether a path is protected:

```sh
factory check path/to/project
factory protects src/app.js path/to/project
```

## Development

Needs Python 3.11 or newer.

```sh
pip install -e ".[dev]"
ruff check .
pytest
```

## How it is made

Claude agents write much of the code here. A person chooses the work, sets the
rules and approves every merge.
