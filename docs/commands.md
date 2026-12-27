# Commands

The commands of the `factory` program that a person would type. Three have their own page:
`factory projects` in [The list of projects](projects.md), `factory benchmark` in
[Benchmark](benchmark.md) and `factory experiment` in
[Machine learning experiments](experiments.md). `factory --help` lists all of them, also those that only the
agents use.

## Seeing what the factory does

- **See when it works next:** `factory schedule` lists the next seven nights with
  their hours and task limits, and says if it is within working hours right now.
- **See what it did:** `factory report` lists each task with its result, working
  time, runs and reviews. With `--days 7` it shows only tasks with work in the
  last 7 days, with their full numbers.

  Below the table, one line shows which step takes the time, for the same tasks as
  the table:

  ```text
  Total working time 85 min: plan 10 min (12%), build 40 min (47%), check 7 min (8%), review 20 min (24%), other 8 min (9%)
  ```

  A step lasts from its own entry in the log to the next entry of that task in the
  same run. "Other" is the rest of the working time, such as getting started,
  publishing and the moment after a review sent work back. The wait between two runs
  doesn't count. If a run was cut off, the time after its last entry isn't known, so
  it doesn't count either. Minutes and shares are rounded so that they add up to the
  total and to 100%. The rows of the table are rounded one by one, so adding those up
  can give a few minutes more or less. The line is left out if there is no working
  time yet.

  Sometimes a run is stopped in the middle and later goes on by itself, for example
  when Claude's usage limit resets. It then records `start` again for the task that it
  was working on. The time from that task's last entry to the new `start` is a wait and
  doesn't count as working time, here, in the table or on the web page. One more line
  says how often this happened and how long the runs waited:

  ```text
  Runs that stopped and went on by themselves: 1 time, waiting 47 min in all. This wait isn't working time.
  ```

  This line counts only the time in which the run worked on no task at all. If several
  tasks were stopped together, that is one stop, even if they go on one after the other.
  But if nothing happens for 5 minutes or more before the next one goes on, that counts
  as another stop. The line appears only if there was such a wait, covers only the
  project shown, and is not on the web page.

  The log has its limits. It doesn't say why a run stopped. If a task went on without a
  new `start`, the log doesn't show the stop, so the wait stays in that task's working
  time. The line above still counts it if another task got a new `start` and the run
  recorded nothing for the 5 minutes or more right before that.

  A task can also go back to you with a question or a plan to approve. If the same run
  goes on with it after your answer, the time from `needs-owner` to that task's next
  `start` isn't working time either, here, in the table or on the web page. Work on
  other tasks in that time still counts. One line says how often this happened and for
  how long:

  ```text
  Tasks waited for the owner within a run: 1 time, 87 min in all. This wait isn't working time.
  ```

  This line counts each task's whole wait, also while the run worked on other tasks, and
  adds up the waits of several tasks at the same time. So it can overlap with the line
  about stopped runs, and the two should not be added together. If your answer comes only
  in a later run, the time between the two runs never counts as working time, and there
  is no such line for it. The line also covers only the project shown and is not on the
  web page.

  This is time, not Claude usage. The times of tasks built at the same time overlap,
  so the total can be longer than the time that really passed.

  The lines after the totals say what fits in a night:

  ```text
  Runs that finished a task: 6, tasks finished: 33, average run from first to last entry: 53 min
  Tasks that fit in an hour of a run at that pace: about 6.3
  ```

  They cover the runs that finished at least one task, meaning that it got a pull
  request. A run's time goes from its first to its last entry, so tasks built at the
  same time count by the time that really passed, not twice. If a run was cut off,
  the time after its last entry isn't known. If it waited because it was stopped
  or because a task went back to you, that time is left out, except for the time in which
  another task was worked on. Waits that overlap are left out only once. The first line
  then says "average run from first to last entry, without the waits". With `--days`,
  they use the same tasks as the table. These lines are not on the web page.

  This is a rough guess: tasks differ in size, and the usage limit can end a run
  earlier. For example, at about 6.3 tasks an hour, a night of five hours has time
  for a little over 30 tasks. This helps to choose
  [`tasks_per_night`](schedule.md).

  Below the time per step it shows how many tasks have a pull request,
  went back to the owner or are unfinished, and the average working time of those
  with a pull request.

  At the end, the report compares the first tries of each Claude model, for
  example:

  ```text
  First tries of each model:

  | First built by | Tasks | Approved at the first review | A stronger model took over |
  | --- | --- | --- | --- |
  | sonnet | 12 | 9 of 11 reviewed | 2 (1 before the first review) |
  | opus | 4 | 3 of 4 reviewed | 0 |

  Model of the first build not known: 40 tasks. They are not in this table.
  opus: 4 tasks are too few to compare. It takes at least 10.
  A task counts for the model that built it first, also if a stronger model took over before the review.
  The lighter model gets the smaller tasks, so a higher share doesn't show that it is better.
  ```

  A task counts for the model of its first build step in the log, even if a
  stronger model took over later. The last column says how often that happened,
  and how often before the first review. An approval then still counts for the
  first model. If the log doesn't say which model did a later build, a stronger one
  may have taken over without the report knowing. The last column then says so, for
  example "0, not known for 1 task". Tasks without a build step are not counted. If
  the log doesn't say which model did the first build, as for older builds, the task
  is "not known". It is never guessed from a later build.

  The log doesn't store an approval, so it is worked out from the order of the
  steps, the same way as on the web page. Tasks that weren't reviewed yet are left
  out of "of ... reviewed". With fewer than 10 tasks built first by a model, the
  report says that this is too few to compare. A higher share doesn't show that a
  lighter model is better, because it gets the smaller, easier tasks.

  This part appears only once a model was saved for a build. With `--days`, it
  covers the same tasks as the table. It is not on the web page.
- **See it as a web page:** `factory dashboard --out page.html` writes one HTML
  file. It shows how many tasks have a pull request, went back to the owner or are
  unfinished, the average working time of those with a pull request, a chart of
  finished tasks per day, the time per step, the kinds of mistakes that reviews
  found, a table of all tasks and the share of tasks that were approved at the first
  review. The log
  doesn't store an approval, and older logs don't say that work was sent back. So that
  share is worked out from the order of the steps. The page works without internet and in dark mode. It fits on phones from 320 pixels
  wide, where only the table of all tasks scrolls sideways, within itself. An
  existing file is replaced.

  The section "Time per step" shows the working time for plan, build, check, review
  and other, each with its minutes, its share and a bar. They are the same numbers as
  in the line of `factory report` without `--days`. Without any working time, the
  page says so instead.

  The section "Mistakes found in reviews" shows each kind of mistake, the number of
  tasks that had it and what the kind means, the most frequent first. A task counts
  once for each kind, and an unknown kind counts as "other". The reviewer's own
  sentences are not on the page. `factory lessons` shows them. The log has reasons
  only for reviews since December 26, 2026, and without any the page says so.

  It also shows the [benchmark](benchmark.md) score of each finished run: the date
  and how many tasks were solved, newest first. A run that did an older list of
  tasks is marked, because its score can't be compared with the others. Held-back
  tasks count only in the total. A run that isn't finished is left out, and the page
  says so. Each run is
  checked against the list of tasks from its own time, which comes from the project's
  Git history. If your copy lacks that history, the page may say that a run may not
  be finished. `git fetch --unshallow` gets the full history. The results
  come from `benchmark/results.jsonl` in the project folder, as it is checked out.
  If a line there can't be read, the command says which one and writes no page.

  Below the benchmark score, a section called "First tries of the builder" shows how
  [`/improve-factory`](benchmark.md#improving-itself) is doing. A first try is what
  a lighter model got right before anyone reviewed its work, so it can't be compared
  with the benchmark score, and a small difference between versions can be luck. There
  is one row for each version of the builder's instructions and each model, in the order
  in which they first appear in the file: the short commit of the version, the model,
  the date of the last result (in UTC), and how many tasks were solved of how many were
  tried. Compare only rows of the same model. Two rounds count each task twice. Held-back tasks count only in the
  total. The results come from `benchmark/first-builds.jsonl`, and a line that can't be
  read stops the command in the same way. Without any results there, the page has no
  such section.

  Add `--pulls FILE` to also see how much of the factory's work gets merged. The page
  then shows how many pull requests were merged, closed without merging and still
  open (drafts count as open), and how many were merged in each week. A week starts
  on Monday, and at most the last 26 weeks are shown. The share merged is the merged
  ones divided by all finished ones, which are those merged or closed without
  merging. Only pull requests from this repo's `claude/factory-` branches count, not
  those from a copy of the repo.

  The command doesn't contact GitHub for the list. You save the list in a file first,
  so these numbers are as old as the file. Replace `OWNER/REPO` with your repo. This
  needs [`gh`](https://cli.github.com), signed in, and [`jq`](https://jqlang.org):

  ```sh
  gh api --paginate \
    "repos/OWNER/REPO/pulls?state=all&per_page=100&sort=created&direction=asc" > pages.json &&
    jq -s add pages.json > pulls.json &&
    factory dashboard --pulls pulls.json --out page.html
  ```

  `state=all` is needed, because GitHub otherwise lists only open pull requests.
  GitHub gives at most 100 at a time, so `--paginate` gets all the pages when there
  are more, and `jq -s add` joins them into one list. Keep these as separate steps.
  If you pipe `gh` into `jq`, a failure after the first page goes unnoticed, and the
  numbers are wrong.

  To see every project of [the list](projects.md) on one page, add `--projects`. Run
  this in the folder with `projects.toml`:

  ```sh
  factory dashboard --projects --out page.html
  ```

  The page starts with an overview. For each project it shows the number of tasks with
  a pull request, the share of first tries that were approved (the same number as
  "Approved at the first review") and the last day it was worked on. Below that, each
  project has its own part with what its own page shows. The benchmark score and the
  first tries of the builder belong to the factory, so they come once, at the end. A
  project without any work only gets the line "No work yet". Work on a project that
  isn't on the list isn't shown.

  A project is called paused if `projects.toml` says so. The command doesn't ask
  GitHub, so it doesn't know about a pause issue. `--projects` can't be used with
  `--project`.

  With `--projects`, the file for `--pulls` has one list for each project, by its name.
  This collects them:

  ```sh
  all="state=all&per_page=100&sort=created&direction=asc"
  rm -rf /tmp/dashboard && mkdir -p /tmp/dashboard/lists
  factory projects | cut -d, -f1 | while read -r repo; do
    name=$(echo "$repo" | tr / +)
    gh api --paginate "repos/$repo/pulls?$all" > /tmp/dashboard/pages.json < /dev/null &&
      jq -s --arg repo "$repo" '{($repo): add}' \
        /tmp/dashboard/pages.json > "/tmp/dashboard/lists/$name.json" ||
      rm -f "/tmp/dashboard/lists/$name.json"
  done
  jq -s add /tmp/dashboard/lists/*.json > /tmp/dashboard/pulls.json &&
    factory dashboard --projects --pulls /tmp/dashboard/pulls.json --out page.html
  ```

  A project that can't be read stays out of the file. Its part then has no section about
  pull requests, because its merge rate isn't known.
- **Morning summary:** `factory summary` lists the tasks of the last 24 hours:
  ready for your yes, waiting for an answer or unfinished. A pull request that
  undoes a broken change comes first. It also lists factory
  pull requests that have been open for longer. It only prints, and sends nothing.

  ```sh
  open="state=open&per_page=100&sort=created&direction=asc"
  { gh api "repos/OWNER/REPO/issues?$open&labels=ready" &&
    gh api "repos/OWNER/REPO/pulls?$open"; } | jq -s add | factory summary
  ```

  `factory summary --projects` [sums up every project](projects.md#sum-up-every-project)
  on the list in one message. It can't be used with `--project`. Run this in the folder
  with `projects.toml`. A project that can't be read stays out of the input, so the
  summary names it as not read.

  ```sh
  open="state=open&per_page=100&sort=created&direction=asc"
  rm -rf /tmp/summary && mkdir -p /tmp/summary/lists
  factory projects | cut -d, -f1 | while read -r repo; do
    name=$(echo "$repo" | tr / +)
    gh api "repos/$repo/issues?$open&labels=ready" > /tmp/summary/ready.json < /dev/null &&
      gh api "repos/$repo/pulls?$open" > /tmp/summary/pulls.json < /dev/null &&
      jq -s --arg repo "$repo" '{($repo): add}' \
        /tmp/summary/ready.json /tmp/summary/pulls.json > "/tmp/summary/lists/$name.json" ||
      rm -f "/tmp/summary/lists/$name.json"
  done
  jq -s add /tmp/summary/lists/*.json | factory summary --projects
  ```
- **See what happened to one task:** `factory history 12` lists each step of issue
  12 with the date, time and run. A blank line means that a different run picked
  it up. Times are in the time zone from `schedule.toml`, or in UTC without that
  file.

  If the reviewer sent the work back, its reasons are below that step. A build shows the
  Claude model behind it, such as `build (sonnet)`, if the run saved it. Older builds
  don't have it.
- **See why reviews sent work back:** `factory lessons` lists the reasons by kind, with
  the kinds that the most tasks had first. The log has them only for reviews since
  December 26, 2026. `/learn-lessons` uses this to suggest lessons for the builder.

## Reviewing in a copy

`/run-task` uses these two commands to find out if the work changed while it was reviewed:

```sh
factory copy ../review-12                     # copies the last commit, and prints which one
factory unchanged claude/factory-12 COMMIT    # fails if the work is no longer that commit
```

The copy isn't connected to GitHub. `factory unchanged` looks at the last commit, at files
that aren't committed, and at the branch on GitHub. It finds a change, but can't prevent
one.

## Specialists

A [specialist](specialists.md) is extra knowledge for one narrow kind of work. `/run-task`
uses these commands:

```sh
factory specialists                                # lists them, and when to use each one
factory specialists data-cleaner --for builder     # shows what the builder gets
factory specialists data-cleaner --for reviewer    # shows what the reviewer checks
```

One command can show up to two specialists. More than two for one task are refused.

## Finding tasks that could be built at the same time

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

It takes up to 30 tasks. It only prints and starts nothing. `/run-queue` uses it to
decide which tasks can be built at once.

## Starting a new project

There are two kinds of project. Both come with passing tests, a README, a
`.gitignore` and a `factory.toml`, in a new folder called `my-app` where you are.

For a tool, a script or anything else in Python, create a small Python project.
It already installs, and has a package called `my_app`:

```sh
factory new my-app
```

For something people open in a browser or on a phone, create a small web page. It
is plain HTML, CSS and JavaScript, with nothing to install or build. One of its two
tests notices when the page names a file that is missing or spelled differently.
They need [Node](https://nodejs.org) 22 or newer:

```sh
factory new my-app --kind web
```

If the folder exists and isn't empty, nothing is changed. The command doesn't run
git or create anything on GitHub. To connect the new project to the factory, run
`git init -b main my-app` and then `factory install my-app`, as
[the install guide](install.md) explains.

## Connecting a project

To let the factory work in another repo, install its agents, skills, forms and
checks there with one command. [Install the factory in another repo](install.md)
explains it from the start. Only Claude has installed the files so far, in one small test app.
The installed copy built one task there, up to a reviewed pull request. Its agents loaded too
late, so general agents followed their instructions.

If the project has no `factory.toml` yet, give the command that runs its tests:

```sh
factory install path/to/project --test "npm test"
```

If it already has one, leave out `--test`. A valid file is kept exactly as it is:

```sh
factory install path/to/project
```

When the factory gets better, bring those files up to date. Files that you changed are
left alone, as [Update the files](install.md#update-the-files) explains:

```sh
factory install path/to/project --update
```

To take the factory out of a project, use `--remove`. It also leaves alone the files that
you changed, as [Take it out again](install.md#take-it-out-again) explains:

```sh
factory install path/to/project --remove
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
protected_paths = [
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
```

`lessons` is for mistakes that the builder keeps making in this project. There can be ten,
each on one line with at most 200 characters.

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
if there is one, is valid. Where the factory is installed, it also checks that
`.claude/`, `CLAUDE.md`, `.mcp.json` and `schedule.toml` are protected, so that agents can't change their
instructions or working hours.

Where the factory is installed, it also checks that the factory's files in the
folder are in `origin/main`, as last fetched, because a scheduled run only sees what
was pushed. It says if `.gitignore` leaves some of them out, since committing doesn't
help then. A file that you deleted, or one that you changed and pushed, is fine. If
you pushed from somewhere else, run `git fetch origin` first.

A line that starts with `error:` says how to fix the problem. The command changes
nothing, doesn't run the tests and doesn't contact GitHub.

## Keeping secrets out

Run this before every push. It checks each new commit and its message for passwords and
keys, including ones that a later commit deleted.

```sh
factory secrets
```

It recognizes common formats, not every possible secret. If it finds one, remove
it from the commit, not just from the file. If the commit was already pushed,
replace the key too.

## Checking the docs

This lists links to files and headings that don't exist, and `factory` commands and
options that the installed version doesn't have. It reads every Markdown file that git tracks, and
changes nothing:

```sh
factory docs
```

Each problem is shown with its file and line. For example, if a guide misspells the
`--days` option of `factory report`:

```text
error: docs/guide.md:12: no option --dayz in factory report
```

Add a path to check another project. Links to websites are not checked. Neither are
the options of other programs on the same line, and placeholders such as `--OPTION`
or `<folder>`.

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

## Checking a website after its launch

This compares a website with the project's files, for a web page that is put online as
it is, without a build step. First get the version that is online: switch to `main` and
pull. Then give the website's address and the project's folder. Leave out the folder to
use the current one:

```sh
factory online https://my-app.vercel.app path/to/project
```

If everything is right, it prints three lines like these:

```text
the page opens without a login
online and the same as in the project: index.html, style.css, greet.js, app.js
asked for 13 files and folders that must stay off the website, and none can be opened
```

Anything wrong gets a line that starts with `error:`, and the command ends with an error
code. For example:

```text
error: app.js differs from the one in the project
error: tests/page.test.mjs can be opened by anyone, but must stay off the website
```

- **The page** must open without a login and be the project's `index.html`. If it is
  something else, such as a login page, the command says so and stops there.
- **The files that the page loads** must be online with the same content. It finds them
  in `index.html` and in the HTML, CSS and JavaScript files that it loads. Only the
  kind of line ending may differ.
- **What must stay off the website** must not open: what `.vercelignore` names, `.git/`,
  and the factory's own files, such as `factory.toml` and everything in `.claude/`. This
  includes files in a repo inside the project, such as a submodule. Some websites show
  the same page for every address. That doesn't count as showing a file.

The command only reads. It asks for one address after the other and sends nothing else
about the project. It never follows a link to another website, and it stops when the
website doesn't answer within 10 seconds, or takes longer than 30 seconds for one answer.

What it can't see:

- All of a `.git/` folder. It asks only for a few files that are always the same, such as
  `.git/config`.
- Files that a script asks for while it runs, or that a web app manifest names. It
  only knows scripts from `<script>` tags and from imports with a fixed address.
- Files from other websites. It doesn't ask for those.
- More than 300 files and folders that must stay off. If there are more, it says how many
  it asked for.
- If the page works. It compares files and doesn't use the page.

It needs git, which reads `.vercelignore`. It was used on one real website, for the
launch of TestIdea and after the next merge.

## Finding code that no test runs

Many test tools can write a coverage report: a file that says, for each line of the
code, how often the tests ran it. `factory untested` reads one in the LCOV format,
which is a common one, and shows where tests are missing. First make the report,
with the recipe for your project.

For JavaScript, with Node 22 or newer and its own test runner:

```sh
node --test --experimental-test-coverage --test-reporter=lcov --test-reporter-destination=lcov.info
factory untested lcov.info
```

The first command writes `lcov.info` and doesn't show the test results. With Node
22 the test files are in the report too, and count in the totals.

For Python, with [`coverage`](https://pypi.org/project/coverage/), which is free.
Here the tests use pytest. Replace `src` with the folder of your code:

```sh
pip install coverage
coverage run --source=src -m pytest
coverage lcov -o lcov.info
factory untested lcov.info
```

The files with the most lines that no test ran come first. For example:

```text
src/price.py: 3 of 8 lines not run, 62% run
  lines 3, 7, 12
src/unused.py: 2 of 2 lines not run, 0% run
  lines 1-2

Total: 5 of 10 lines not run, 50% run, in 2 files
```

It shows 10 files, or as many as you give with `--limit 3`. The totals always cover
all files. Files where every line was run aren't listed.

Only the lines in the report are counted. A range such as `12-18` ends where a line
was run, so it can include lines that the report leaves out. `coverage` leaves out
blank lines and comments. Node lists them too, so there they are counted.

**A line that was run isn't always a line that was checked.** A test can run code
without looking at its result. And a file that no test loads may be missing from the
report: Node leaves it out, while `--source` makes `coverage` include it.

The command only reads the report. It runs no tests and changes nothing.

## Checking for known security problems

See if a Python project uses a package version with a known security problem. Run
this in the project's own Python environment, so that `pip freeze` lists the
project's packages:

```sh
pip freeze | factory vulnerable
```

It looks up each `name==version` line in [PyPI](https://pypi.org)'s data and prints a
line for each problem: the package, the version, the problem's id, a CVE id (the
number most other places use for it) if there is one, and the versions that fix it.
For example, shortened, for an old version of jinja2:

```text
jinja2 2.4.1: PYSEC-2014-82 (CVE-2014-0012), fixed in 2.7.3, 2.7.2
...
jinja2 2.4.1: GHSA-cpwx-vrp4-4pq7 (CVE-2025-27516), fixed in 3.1.6
error: found 9 known security problems in 1 package
```

Problems that have been withdrawn don't count. If everything was checked and nothing
was found, it says `no known security problems in 8 packages`, with your number.

A line that isn't `name==version`, and a package that can't be looked up, get an
error line that says it was not checked. The others are still checked. The command
ends with an error code if it found a problem or couldn't check something, also if it
got no packages at all.

A project installed from its own folder is such a line, so the command then ends
with an error. `pip freeze --exclude-editable` leaves out the packages installed in
editable mode, as with `pip install -e`. `pip freeze` also leaves out pip itself,
unless you add `--all`.

The command changes and installs nothing. Only package names and versions are sent to
PyPI, which is free and needs no account.
