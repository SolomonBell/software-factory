# Commands

You type these commands in a terminal. Most use the folder you are in if you leave out the
path. `factory --help` lists them all, and `factory report --help` shows every option of one.
[Words to know](using-it.md#words-to-know) explains words such as repo, pull request and run.

| Command | What it does |
| --- | --- |
| **[Seeing what the factory does](#seeing-what-the-factory-does)** | |
| [`factory schedule`](#factory-schedule) | Shows when the factory may work |
| [`factory report`](#factory-report) | Lists all tasks with results and times |
| [`factory dashboard`](#factory-dashboard) | Makes a web page with charts |
| [`factory summary`](#factory-summary) | Sums up the last 24 hours |
| [`factory history`](#factory-history) | Lists every step of one task |
| [`factory lessons`](#factory-lessons) | Shows why reviews sent work back |
| **[Starting a new project](#starting-a-new-project)** | |
| [`factory new`](#factory-new) | Creates a small project to start from |
| **[Connecting a project](#connecting-a-project)** | |
| [`factory install`](#factory-install) | Puts the factory in a repo or takes it out |
| [`factory check`](#factory-check) | Checks the settings file |
| [`factory doctor`](#factory-doctor) | Finds problems in a project's setup |
| [`factory projects`](#factory-projects) | Lists the factory's projects |
| **[Checking a project](#checking-a-project)** | |
| [`factory secrets`](#factory-secrets) | Looks for passwords and keys |
| [`factory docs`](#factory-docs) | Finds broken links in guides |
| [`factory outdated`](#factory-outdated) | Finds Python packages with a newer release |
| [`factory vulnerable`](#factory-vulnerable) | Finds packages with known security problems |
| [`factory untested`](#factory-untested) | Finds code that no test runs |
| [`factory online`](#factory-online) | Checks a website after its launch |
| **[Experiments and scores](#experiments-and-scores)** | |
| [`factory experiment`](#factory-experiment) | Finds the best machine learning model |
| [`factory benchmark`](#factory-benchmark) | Scores the factory on its own old tasks |
| **[Commands for the agents](#commands-for-the-agents)** | |
| [`factory task`](#factory-task) | Says if an issue may be built |
| [`factory plan`](#factory-plan) | Checks the plan for an app |
| [`factory next`](#factory-next) | Picks the next task and claims it |
| [`factory together`](#factory-together) | Shows which tasks can be built at once |
| [`factory specialists`](#factory-specialists) | Shows extra instructions for special work |
| [`factory record`](#factory-record) | Writes a step in the run log |
| [`factory changes`](#factory-changes) | Fails if a branch changes protected files |
| [`factory copy`](#factory-copy) | Copies the work for a review |
| [`factory unchanged`](#factory-unchanged) | Fails if the work changed during its review |
| [`factory pictures`](#factory-pictures) | Puts pictures online for a pull request |

## Seeing what the factory does

Except for `schedule`, these read the run log, the factory's diary of every step, from
GitHub, and change nothing there. Add `--project OWNER/REPO` to see another project from
[the list](projects.md).

### `factory schedule`

See the hours and task limits of the next seven nights, and if the factory may work now.

```sh
factory schedule
```

[Set up the schedule](schedule.md) explains how to change the hours.

### `factory report`

See what became of each task: its result, working time, runs and reviews.

```sh
factory report            # all tasks
factory report --days 7   # tasks with work in the last 7 days, with their full numbers
```

The lines below the table say:

- **Total working time:** how long each step took. This is time, not Claude usage. Tasks
  built side by side each count in full.
- **Runs that stopped, tasks that waited for the owner:** waits, which aren't working time.
- **Pull request, back to the owner, unfinished:** how many tasks ended in each way.
- **Tasks that fit in an hour of a run:** a rough guess that helps to choose
  [`tasks_per_night`](schedule.md). Tasks differ in size, and the usage limit can end a run early.
- **First tries of each model:** how often the first review approved each Claude model's work.
  A higher share doesn't show that a lighter model is better, because it gets the easier tasks.
- **Tasks with and without a specialist:** how many tasks had a [specialist](specialists.md), how many
  of the reviewed ones were approved at the first review, and the usual working time. Half of the
  finished tasks took that long or less. A second table says the same for each specialist, also your
  own. It appears once a task was built with one.
  - A task counts by its first build. Tasks from before the log had an entry for specialists are left
    out, and the report says how many.
  - With fewer than ten tasks in a line, the report says that they are too few to compare.
  - A difference doesn't show that the specialist caused it. The planner picks one for other kinds of
    tasks than the rest, and in the factory's own projects, many of the first ones were made to try one
    out. A specialist also gives the reviewer extra checks, so its reviews can be stricter.

[How the report counts](how-it-works.md#how-the-report-counts-time-and-first-tries) says more.

### `factory dashboard`

Make an offline web page about the factory's work. Choose a regular file
separate from the pull export, benchmark files and project settings. The command
writes a private temporary page in the same directory and replaces the named
page only after writing succeeds. It refuses symbolic links as destinations.

```sh
factory dashboard --out page.html
```

It shows the finished tasks per day, the share approved at the first review and a table of all
tasks. It also has these sections:

- **Time per step:** the same numbers as in `factory report`.
- **Mistakes found in reviews:** each kind of mistake, and how many tasks had it.
- **Benchmark score:** how many tasks each finished run of the [benchmark](benchmark.md)
  solved, from `benchmark/results.jsonl`. If the page says that history is missing, run
  `git fetch --unshallow`.
- **First tries of the builder:** what a lighter model got right before any review, for each
  version of the builder's instructions, from `benchmark/first-builds.jsonl`. Compare only
  rows of the same model. A small difference can be luck.

The dashboard rejects repeated JSON fields in either score file. If a recorded
short commit matches multiple distinct versions in the first-build history,
verify the original commit IDs before comparing scores. The dashboard preserves
the previous page when the evidence is ambiguous.

**Every project on one page.** Run this in the folder with `projects.toml`:

```sh
factory dashboard --projects --out page.html
```

**How much gets merged.** With `--pulls`, the page also shows how many of the factory's pull
requests were merged, closed or are still open. The numbers are as old as the file that you
give it. To make that file, you need [`gh`](https://cli.github.com), signed in, and
[`jq`](https://jqlang.org). Write your repo for `OWNER/REPO`:

```sh
(
  tmp=$(mktemp -d) || exit 1
  trap 'rm -rf "$tmp"' EXIT
  gh api --paginate \
    "repos/OWNER/REPO/pulls?state=all&per_page=100&sort=created&direction=asc" > "$tmp/pages" &&
    jq -s add "$tmp/pages" > "$tmp/pulls" &&
    factory dashboard --pulls "$tmp/pulls" --out page.html
)
```

Without `state=all`, GitHub lists only open pull requests. These examples
remove the raw GitHub exports on exit. Keep the resulting `page.html` private.

For several projects, use the following command. A failed download skips the
whole project’s pull statistics and prints its name to standard error. Missing
statistics do not imply zero merges. Other projects and log data remain visible.

```sh
(
  tmp=$(mktemp -d) || exit 1
  trap 'rm -rf "$tmp"' EXIT
  all="state=all&per_page=100&sort=created&direction=asc"
  factory projects > "$tmp/projects" || exit 1
  while IFS=, read -r repo rest; do
    if gh api --paginate "repos/$repo/pulls?$all" > "$tmp/pages" < /dev/null; then
      jq -s --arg repo "$repo" '{($repo): add}' "$tmp/pages" || exit 1
    else
      echo "Pull statistics unavailable for $repo" >&2
    fi
  done < "$tmp/projects" > "$tmp/lists"
  jq -s 'add // {}' "$tmp/lists" > "$tmp/pulls" &&
    factory dashboard --projects --pulls "$tmp/pulls" --out page.html
)
```

### `factory summary`

Get a short message about the last 24 hours: what is ready for your yes, waits for an answer or
is unfinished. A pull request that undoes a broken change comes first. Factory pull requests
that have been open for longer are listed too. It only prints, and sends nothing.

Add `--recovery` to include a shared queue snapshot in UTC, including with
`--project` or `--projects`. A heartbeat renews ownership without recording task
progress. Expiry permits another eligible claim subject to schedule and pause
rules. A stop releases the claim. This option never starts or stops a worker.

Use `gh` and `jq` to collect every page before starting the summary. Replace
`OWNER/REPO` with the project name. A failed download stops this example.

```sh
(
  tmp=$(mktemp -d) || exit 1
  trap 'rm -rf "$tmp"' EXIT
  open="state=open&per_page=100&sort=created&direction=asc"
  gh api --paginate "repos/OWNER/REPO/issues?$open&labels=ready" > "$tmp/issues" &&
    gh api --paginate "repos/OWNER/REPO/pulls?$open" > "$tmp/pulls" &&
    jq -es add "$tmp/issues" "$tmp/pulls" > "$tmp/items" &&
    factory summary < "$tmp/items"
)
```

To [sum up every project](projects.md#sum-up-every-project), run this in the folder
with `projects.toml`. The summary marks a project as unread if either download
fails, even after some pages arrived.

```sh
(
  tmp=$(mktemp -d) || exit 1
  trap 'rm -rf "$tmp"' EXIT
  open="state=open&per_page=100&sort=created&direction=asc"
  factory projects > "$tmp/projects" || exit 1
  while IFS=, read -r repo rest; do
    gh api --paginate "repos/$repo/issues?$open&labels=ready" > "$tmp/issues" < /dev/null &&
      gh api --paginate "repos/$repo/pulls?$open" > "$tmp/pulls" < /dev/null ||
      continue
    jq -s --arg repo "$repo" '{($repo): add}' "$tmp/issues" "$tmp/pulls" || exit 1
  done < "$tmp/projects" > "$tmp/lists"
  jq -s 'add // {}' "$tmp/lists" > "$tmp/items" &&
    factory summary --projects < "$tmp/items"
)
```

### `factory history`

See each step of one task, here issue 12, with its time and run.

```sh
factory history 12
```

A blank line means that another run went on with the task. If a review sent the work back, its
reasons are below that step. A build shows its Claude model and its specialists if the
log has them, such as `build (opus, data-cleaner)`.

### `factory lessons`

See why reviews sent work back, with the most common kind of mistake first.

```sh
factory lessons
```

The log has reasons only since December 26, 2026. `/learn-lessons` turns them into
[lessons](how-it-works.md#why-it-works-this-way) for the builder.

## Starting a new project

### `factory new`

Start with a small project that already has passing tests, a README, a `.gitignore` and a
`factory.toml`. It goes in a new folder, here `my-app`.

For a tool or script, create a small Python project:

```sh
factory new my-app
```

For something people open in a browser, create a small web page. Its tests need
[Node](https://nodejs.org) 22 or newer:

```sh
factory new my-app --kind web
```

A folder that isn't empty is left alone. To connect the project to the factory, run
`git init -b main my-app`, then [`factory install my-app`](install.md).

## Connecting a project

### `factory install`

Put the factory's files in another repo, as [the install guide](install.md) explains step by
step. The first time, give the command that runs the project's tests:

```sh
factory install path/to/project --test "npm test"
```

If the project already has a `factory.toml`, leave out `--test`. A valid file is kept as it is.

Later, [update the files](install.md#update-the-files) or
[take them out](install.md#take-it-out-again). Files that you changed are left alone:

```sh
factory install path/to/project --update
factory install path/to/project --remove
```

### `factory check`

Find mistakes in `factory.toml`, and see how the factory understood it.

```sh
factory check path/to/project
```

This file tells the agents how to test the project and what to leave alone. `factory install`
and `factory new` write a first one. Edit it to fit your project:

```toml
[project]
name = "my-app"
priority = 1                  # lower numbers go first

[commands]
setup = "npm ci"              # optional
test = "npm test"

[rules]
protected_paths = [           # what agents must not change
    "factory.toml",
    "schedule.toml",
    ".github/**",
    ".claude/**",
    "**/CLAUDE.md",
    "**/.mcp.json",
    "secrets/**",
]
style = "Follow the existing code. Keep functions short."
lessons = ["Try every new command with an empty file too."]   # optional

[specialists.data-cleaner]    # optional
rules = ["Dates in this project are always month first."]
```

`lessons` is for mistakes that the builder keeps making: at most ten, each on one line with
up to 200 characters. [Specialists](your-specialists.md) explains the last
part. `factory.toml` and the folder `.specialists` are always protected, without being listed.

### `factory doctor`

Check the whole setup before the first night run.

```sh
factory doctor path/to/project
```

It checks git, `factory.toml`, `schedule.toml` and that the programs in the test command are
there. A line that starts with `error:` says how to fix the problem.

If the factory is installed, it also checks that its instructions are protected and that its
files are in `origin/main`, your computer's last copy of GitHub's `main`. A scheduled run sees
only what was pushed. It says if `.gitignore`, the list of files that git skips, leaves some
out. If you pushed from elsewhere, first run `git fetch origin`.

It changes nothing, doesn't run the tests and doesn't contact GitHub.

### `factory projects`

List the projects that one factory works on, in the order of work.

```sh
factory projects
```

[The list of projects](projects.md) explains more.

## Checking a project

These change nothing in your project.

### `factory secrets`

Run this before every push. It looks for passwords and keys in your new commits and their
messages, also for ones that a later commit deleted.

```sh
factory secrets
```

It knows common formats, not every secret. If it finds one, take it out of the commit itself,
not just the file. If it was already pushed, also replace the key.

### `factory docs`

Find broken links to files and headings, and `factory` commands and options that don't exist.
It reads every Markdown file (`.md`) that git tracks.

```sh
factory docs
```

Each problem has its file and line:

```text
error: docs/guide.md:12: no option --dayz in factory report
```

It doesn't check links to websites.

### `factory outdated`

See which packages in a Python project's `pyproject.toml` have a newer release.

```sh
factory outdated path/to/project
```

```text
pytest (dev): >=9,<10, newest 9.2.0, allowed
ruff (dev): >=0.16,<0.17, newest 0.17.8, not allowed
```

"Allowed" means that the versions in your file include the newest one. Only the packages'
names are sent to [PyPI](https://pypi.org), the free public list of Python packages.

### `factory vulnerable`

Find installed Python packages with a known security problem. Run it in the project's own
Python environment. It reads the list that `pip freeze` prints:

```sh
pip freeze --exclude-editable | factory vulnerable
```

`--exclude-editable` leaves out your own project if you installed it with `pip install -e`,
because it can't be looked up.

Each problem gets a line with its public number (CVE) and the versions that fix it:

```text
jinja2 2.4.1: GHSA-cpwx-vrp4-4pq7 (CVE-2025-27516), fixed in 3.1.6
```

A package that couldn't be checked gets an error. Only names and versions are sent to PyPI.

### `factory untested`

Find code that no test runs. It reads a coverage report, a file that says how often the tests
ran each line, in the common LCOV format.

For JavaScript, with Node 22 or newer. The first command doesn't show the test results:

```sh
node --test --experimental-test-coverage --test-reporter=lcov --test-reporter-destination=lcov.info
factory untested lcov.info
```

For Python, with pytest and the free [`coverage`](https://pypi.org/project/coverage/). Write
your code's folder for `src`:

```sh
pip install coverage
coverage run --source=src -m pytest
coverage lcov -o lcov.info
factory untested lcov.info
```

The files with the most missed lines come first:

```text
src/price.py: 3 of 8 lines not run, 62% run
  lines 3, 7, 12
src/unused.py: 2 of 2 lines not run, 0% run
  lines 1-2

Total: 5 of 10 lines not run, 50% run, in 2 files
```

It shows 10 files, or as many as you say with `--limit 3`.

**A line that was run isn't always a line that was checked.** A test can run code without
looking at its result. With Node, a file that no test loads is missing from the report.

### `factory online`

Check a website after its launch, if its files go online as they are, without a build step.
Switch to `main` and pull first, so that your folder has the same version.

```sh
factory online https://my-app.vercel.app path/to/project
```

If all is well, it prints lines like these:

```text
the page opens without a login
online and the same as in the project: index.html, style.css, greet.js, app.js
asked for 14 files and folders that must stay off the website, and none can be opened
```

It gives an error if the page asks for a login, a file differs or is missing, or a private file
can be opened. Private are `.git/`, the factory's own files and what `.vercelignore` names.
[The launch guide](launch.md) says what to do with an error.

It can't see:

- if the page works
- all of `.git/`, because it asks only for a few well-known files
- files that a script loads while it runs, or that a web app manifest names
- files from other websites, and more than 300 private ones

## Experiments and scores

### `factory experiment`

Try many machine learning models and compare them. This shows the plan of a finished example:

```sh
factory experiment plan examples/digits/experiment
```

[Machine learning experiments](experiments.md) explains the rest.

### `factory benchmark`

Measure how well the factory builds, with its own old tasks. This lists them:

```sh
factory benchmark list
```

[Benchmark](benchmark.md) explains the rest.

## Commands for the agents

Claude's agents type these, and you rarely need them. `/run-task` uses most of them,
`/run-queue` uses `next` and `together`, `/run-idea` uses `plan`, and `/take-pictures` uses
`pictures`. In the examples, 12 is the number of an issue.

### `factory task`

Checks that an issue may be built, such as that the owner wrote it and it is labeled `ready`.
Then it prints the task.

```sh
gh api repos/OWNER/REPO/issues/12 | factory task
```

### `factory plan`

Checks the plan for a [small app](ideas.md). With `--step 2` it shows only that step, for the
builder. With `--stories` it shows only the hidden tests, for the tester.

```sh
factory plan < plan.md
```

### `factory next`

Picks the next task and claims it, so that no other run takes it. **It writes to the run log on
GitHub.** [`/run-queue`](../.claude/skills/run-queue/SKILL.md) shows how to put GitHub's open
issues and pull requests in the file.

```sh
factory next < open.json
```

If there is nothing to do, it prints `Stop:` and the reason. `--now` ignores the working hours
and the nightly limit.

### `factory together`

Shows which tasks change different files, so that they can be built at the same time. Give it up
to 30 tasks with the files that their plans change. `docs/**` is everything in `docs`.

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

It prints the largest group that fits, and why the others wait:

```text
Together: 12, 14
Waiting:
  15: clashes with 12 on docs/start.md (12 lists docs/**)
  16: lists no files, so it can't be grouped
```

### `factory specialists`

Lists the [specialists](specialists.md), extra instructions for one kind of work. With one or
two names, it shows the part for the `builder` or the `reviewer`. More than two are refused.

```sh
factory specialists
factory specialists data-cleaner --for builder
```

It includes what the project in this folder [changed about them](your-specialists.md).
For another folder, add `--root FOLDER`.

### `factory record`

Adds a step or a result of a task to the run log. **It writes to GitHub.** `RUN` is the name
that `factory next` printed.

```sh
factory record RUN 12 build --model opus
```

It fails if another run has taken over, or if the reviewer sent the work back three times in a
row. `factory record --help` lists the steps.

### `factory changes`

Fails if the branch changes a file that `factory.toml` protects.

```sh
factory changes
```

### `factory copy`

Copies the last commit to a new folder for the reviewer, without a connection to GitHub. It
prints which commit that is.

```sh
factory copy ../review-12
```

### `factory unchanged`

Fails if the work, or its branch on GitHub, is no longer the commit that was reviewed. It finds
a change, but can't prevent one. `COMMIT` is what `factory copy` printed.

```sh
factory unchanged claude/factory-12 COMMIT
```

### `factory pictures`

Puts pictures online, and prints the text that shows them in a pull request. **It pushes them
to a branch of their own,** `claude/factory-pictures`.

```sh
factory pictures OWNER/REPO 12 result-phone.png
```
