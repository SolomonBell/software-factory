# Software factory

You write a task as a GitHub issue. Claude agents plan it, build it, test it and
review it. You approve the merge. It is designed to work through the task list
overnight, at a set time or on demand, until your spare Claude usage runs out.

```mermaid
flowchart LR
    queue["Task queue<br/>you write an issue"] --> planner[Planner]
    guard["Usage guard<br/>start, stop, resume"] --> planner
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
| 3. Run until it's used up | Schedule, start on demand, stop and resume at the usage limit, run log | Not started |
| 4. Measure and route | Quality benchmark, dashboard, morning summary, model routing | Not started |
| 5. Parallel builders | Two or three agents on tasks that touch different files | Not started |
| 6. Many projects | One queue that balances work across repos | Not started |
| 7. Specialist and idea agents | Security, docs, test coverage and dependency agents, plus suggested issues | Not started |
| 8. One-command setup | Anyone can install the factory in their own repo | Not started |

Phases 1 to 3 are the core factory. The rest builds on it.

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
