# Software factory

You write a task as a GitHub issue. Claude agents plan it, build it, test it and
review it. You approve the merge. It is designed to work through the task list
overnight, at a set time or on demand, until your spare Claude usage runs out.
The end goal: write an idea in a doc, and get a finished app with little help.
Apart from a Claude subscription, it only uses things that are free.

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

[How it works](docs/how-it-works.md) follows one task from issue to merge and
explains the design.

## Status

| Phase | What it adds | State |
| --- | --- | --- |
| **Core factory** | | |
| 1. Foundation | Task form, project settings, automated tests, merge rules, secrets check | Done |
| 2. One supervised task | Planner, builder and reviewer, run while watched | Done |
| 3. Run until it's used up | Schedule, start on demand, stop and resume at the usage limit, run log | In use, first nights being tested |
| **Proof that it works** | | |
| 4. First idea to app | Idea to plan, starter template, hidden tests | In progress |
| 5. Get it online | Previews, launch step, easy undo | In progress |
| 6. Measure | Benchmark, dashboard, morning summary | In progress |
| 7. Improve itself | Self-improvement loop, model routing | In progress |
| **Bigger and wider** | | |
| 8. Parallel builders | Two or three agents on tasks that touch different files | Not started |
| 9. Many projects | One queue that balances work across repos | In progress |
| 10. Specialist and idea agents | Security, docs, test coverage and dependency agents, plus suggested issues | Not started |
| 11. One-command setup | Anyone can install the factory in their own repo | In progress |
| 12. Idea to finished app | A full-size app, from a doc to online | Not started |

## Running a task

1. Open an issue with the **Factory task** form and add the `ready` label.
2. Open this repo in Claude Code and type `/run-task 12`, with your issue number.
3. Read the pull request it opens, and merge it if you're happy.

| Agent | Job | Can change files |
| --- | --- | --- |
| [Planner](.claude/agents/planner.md) | Writes a short plan, or asks you questions | No |
| [Builder](.claude/agents/builder.md) | Writes the code and its tests on a separate branch | Yes |
| [Reviewer](.claude/agents/reviewer.md) | Tries the result without hearing the builder's explanation | No |
| [Idea planner](.claude/agents/idea-planner.md) | Turns an idea into user stories and build steps | No |
| [Tester](.claude/agents/tester.md) | Uses a finished app and checks the stories, which the builder never sees | No |

"No" is an instruction to the agent, not a lock: it can still run commands.

[`/run-task`](.claude/skills/run-task/SKILL.md) connects them. Some rules are
checked by code, because an agent could misread an instruction:

- `factory task` accepts only issues that the repo's owner wrote and labeled.
- `factory changes` fails if a branch touches a protected file. It reads the
  rules from the main branch, so a branch can't loosen its own.
- `factory secrets` looks for passwords and keys before each push.

Every change that alters what the project can do also updates its README, and the
reviewer checks that. The agents are told to do this. No program checks it.

If the change can be seen in a browser, the pull request shows pictures of it on a
phone and a computer, so you can judge it without running anything. They are kept
on the `claude/factory-pictures` branch.

After two rounds of review without approval, the task goes back to you with the
`needs-owner` label.

### Tasks that could run at the same time

`factory together` shows which waiting tasks change different files, so that they
could be built at the same time. Give it each task's number and the files its plan
changes. A file can be a pattern: `*` stays within one folder, and `docs/**` is
everything in `docs`.

```sh
factory together <<'END'
[
  {"number": 12, "files": ["src/app.py", "docs/**"]},
  {"number": 14, "files": ["src/clock.py"]},
  {"number": 15, "files": ["docs/start.md"]},
  {"number": 16, "files": []}
]
END
```

It prints the largest group without a clash, and why each other task has to wait:

```text
Together: 12, 14
Waiting:
  15: clashes with 12 on docs/start.md (12 lists docs/**)
  16: lists no files, so it can't be grouped
```

It takes up to 30 tasks. It only prints: it starts nothing, and the queue doesn't
use it yet.

## Building an idea

An issue with the `idea` label can be a whole small app. The factory writes a plan
for you to approve, builds it step by step on one branch, checks it against hidden
tests and opens one pull request. [From an idea to an app](docs/ideas.md) explains
how to use it.

## Running the queue

`/run-queue` works through every ready issue, oldest first. It is made to run as a
Claude scheduled task, up to once an hour at night. [Set up the
schedule](docs/schedule.md) explains how to switch it on.

- **Start now:** type `/run-queue now` in Claude Code.
- **Pause:** open an issue with the **Pause the factory** form. You can give a
  date, such as the end of exams, or close the issue when you want it to go on.
- **See when it works next:** `factory schedule` lists the next seven nights with
  their hours and task limits, and says if it is within working hours right now.
- **See what it did:** `factory report` lists each task with its result, working
  time, runs and reviews. With `--days 7` it shows only tasks with work in the
  last 7 days, with their full numbers.
  Below that it shows how many tasks have a pull request,
  went back to the owner or are unfinished, and the average working time of those
  with a pull request.
- **See it as a web page:** `factory dashboard --out page.html` writes the same
  numbers to one HTML file, with a chart of finished tasks per day, a table of all
  tasks and the share of tasks that were approved at the first review. The log
  doesn't store the reviewer's verdict, so that share is worked out from the order
  of the steps. The page works without internet, on a phone and in dark mode. An
  existing file is replaced.
- **Morning summary:** `factory summary` lists the tasks of the last 24 hours:
  ready for your yes, waiting for an answer or unfinished. A pull request that
  undoes a broken change comes first. It also lists factory
  pull requests that have been open for longer. It only prints, and sends nothing.

  ```sh
  open="state=open&per_page=100&sort=created&direction=asc"
  { gh api "repos/OWNER/REPO/issues?$open&labels=ready" &&
    gh api "repos/OWNER/REPO/pulls?$open"; } | jq -s add | factory summary
  ```
- **See what happened to one task:** `factory history 12` lists each step of issue
  12 with the date, time and run. A blank line means that a different run picked
  it up. Times are in the time zone from `schedule.toml`, or in UTC without that
  file.

Claude can't tell a run how much usage is left, so a run simply works until it is
cut off. Finished steps are already on GitHub, and a later run continues from
there. Three things keep that safe:

- **One run at a time.** A run claims a task by adding a line to a log on the
  `claude/factory-log` branch. If two runs try at once, GitHub refuses one of
  them.
- **Cut-off runs are replaced.** After two hours of silence a run counts as over.
  If it wakes up later, it finds out before it changes anything on GitHub.
- **No endless retries.** A task that was cut off five times is skipped.

If a merged change breaks something, tell Claude Code what is wrong with
`/undo-change`. It finds the change, and opens a pull request that takes it out and
adds a test for the problem. The queue does this by itself when the tests fail on
main, and starts nothing new until you have merged or closed that pull request. If
it can't find a change to undo, it opens a pause issue that says what is wrong.

If you don't want a task any more, close its issue as well as its pull request.
Otherwise a later run may build it again.

You can [list the projects](docs/projects.md) the factory is to work on, though
the queue does not use the list yet.

## Starting a new project

There are two kinds of project. Both come with a passing test, a README, a
`.gitignore` and a `factory.toml`, in a new folder called `my-app` where you are.

For a tool, a script or anything else in Python, create a small Python project.
It already installs, and has a package called `my_app`:

```sh
factory new my-app
```

For something people open in a browser or on a phone, create a small web page. It
is plain HTML, CSS and JavaScript, with nothing to install or build. Its test needs
[Node](https://nodejs.org) 22 or newer:

```sh
factory new my-app --kind web
```

If the folder exists and isn't empty, nothing is changed. The command doesn't run
git or create anything on GitHub.

## Connecting a project

To let the factory work in another repo, install its agents, skills, task form and
checks there with one command. [Install the factory in another repo](docs/install.md)
explains it from the start. No run has been tested in another repo yet.

```sh
factory install path/to/project --test "npm test"
```

The rest of this section is about one of the files it writes.

Each project the factory works on has a `factory.toml` in its root. It tells the
agents how to test the project and what to leave alone. Write a starter file with
the command that runs the project's tests:

```sh
factory init path/to/project --test "npm test"
```

Leave out the path to use the current folder. The project gets the folder's name
unless you add `--name "my-app"`. If there is already a `factory.toml`, it is left
unchanged.

Then edit the file to fit the project. For example:

```toml
[project]
name = "my-app"
priority = 1                  # lower numbers go first

[commands]
setup = "npm ci"              # optional
test = "npm test"

[rules]
protected_paths = ["factory.toml", ".github/**", "secrets/**"]
style = "Follow the existing code. Keep functions short."
```

Check the file, and see whether a path is protected:

```sh
factory check path/to/project
factory protects src/app.js path/to/project
```

`factory check` also shows the settings it found, so you can see whether it
understood your file.

Before the first night run, check the rest of the setup:

```sh
factory doctor path/to/project
```

It prints one line per check: the folder is a git repo with a remote called
origin, `origin/main` is there, `factory.toml` is valid, git has a name and email
for commits, the programs in the test command can be found, and `schedule.toml`,
if there is one, is valid. A line that starts with `error:` says how to fix the
problem. It changes nothing, doesn't run the tests and doesn't contact GitHub.

## Keeping secrets out

Run this before every push. It checks each new commit for passwords and keys,
including ones that a later commit deleted.

```sh
factory secrets
```

It recognizes common formats, not every possible secret. If it finds one, remove
it from the commit, not just from the file. If the commit was already pushed,
replace the key too.

## Checking the docs

This lists links to files and headings that don't exist, and `factory` commands that
the installed version doesn't have. It reads every Markdown file that git tracks, and
changes nothing:

```sh
factory docs
```

Add a path to check another project. Links to websites are not checked.

## Measuring the factory

The benchmark lets the agents redo ten tasks that the factory finished before, and
scores the results with hidden checks. It shows if a change to the factory's
instructions helps. No full run has been done yet. [How it works](docs/benchmark.md).

## Checking for newer packages

See which packages of a Python project are behind. Leave out the path to use the
current folder:

```sh
factory outdated path/to/project
```

It reads the packages in `pyproject.toml`, including the optional groups. For each
one it prints the version range in the file, the newest release on PyPI and if the
range already allows it:

```text
pytest (dev): >=9,<10, newest 9.2.0, allowed
ruff (dev): >=0.16,<0.17, newest 0.17.8, not allowed
```

Test versions and withdrawn releases don't count. A package that can't be checked
gets an error line, and the others are still shown. The command changes and
installs nothing. It sends only the names of the packages to
[PyPI](https://pypi.org), which is free and needs no account.

## Development

Needs Python 3.11 or newer.

```sh
pip install -e ".[dev]"
ruff check .
pytest
```

The tests of the web page need Node 22 or newer, and are skipped without it.

When you report a problem, include the output of `factory --version`.

## How it is made

Claude agents write much of the code here. A person chooses the work, sets the
rules and approves every merge.

## License

You may read this code, but not copy, change or use it without written permission from
Solomon Bell. The [license](LICENSE) has the exact terms.
