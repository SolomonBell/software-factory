# Using the factory

This page is for the owner. The [license](../LICENSE) doesn't allow others to use the factory yet.

**Looking for something quickly?** [Give it a task](#using-it), [pause it](#pause-it), [change its
hours](#change-its-hours), or [set it up on a computer](#working-on-the-factory-itself).

## Words to know

| Word | What it means |
| --- | --- |
| Agent | Claude with one job and its own instructions, such as building or reviewing |
| Repo | A project's folder on GitHub, with its whole history |
| Issue | A note on GitHub that describes a task |
| Branch | A separate copy to work on, so that nothing else is touched |
| Pull request | Finished work that waits for a yes |
| Merge | Saying yes, which puts the work in `main`, the real copy |
| Run | One time that the factory starts, works through the task list and stops |
| Owner | The person whose project it is. Only the owner's tasks count |

## Using it

**Give it a task.** Open an issue with the **Factory task** form and add the label
`ready`. The next scheduled run builds it. To start at once, open this repo in Claude
Code and type `/run-task 12` with your issue number, or `/run-queue now` for all.

**Ask for suggestions.** Type `/find-work` in Claude Code. It opens up to five issues
with the label `suggestion`. Add `ready` to accept one, or close it to say no.

**Answer when a task comes back.** If the factory needs you, it writes a comment on the
issue and adds the label `needs-owner`. Answer in a comment on the same issue. Keep the
label `ready` and remove `needs-owner`. The next scheduled run then goes on with it.

**Look at the result.** Read the pull request, and merge it if you're happy. If you
don't want it, close both the pull request and its issue. For another try, close only the pull request,
keep the label `ready`, and write in a comment on the issue what should be different. Then type
`/run-task 12`. A scheduled run or `/run-queue` doesn't build such a task again by itself. Only one that
you had started with `/run-task` can start again, as long as its issue is open and `ready`.

**Undo a change.** If a merged change breaks something, type `/undo-change`. It finds the change and
suggests taking it out.

**See what it did.** These work in a terminal, once the program is
[installed](#working-on-the-factory-itself). [Commands](commands.md) explains them:

```sh
factory report                      # task results and times, and comparisons of models and specialists
factory dashboard --out page.html   # a web page with time per step, mistakes and benchmark scores
factory dashboard --projects --out all.html   # every project on one page
factory history 12                  # every step of one task
factory schedule                    # when it may work next
```

You can also have it build [a whole app from an idea](ideas.md), [put an app online](launch.md) or
[search for the best machine learning model](experiments.md).

### Pause it

Open an issue with the **Pause the factory** form. You can give a date, such as the end of exams. To go
on earlier, close the issue.

### Change its hours

They are in [`schedule.toml`](../schedule.toml). [Set up the schedule](schedule.md) explains each line.
Through January 17, 2027, the factory works around the clock. After that, it starts tasks from 2 to 7 AM
Pacific time, at most two a night. The last two nights before Claude's weekly limit resets, early on
Friday and Saturday, have no limit.

## What still needs the owner's yes

An agent may never merge during a run. For now, the owner has handed over two things:

- Claude may merge finished work from the project's outline, outside the runs, once the tests and
  the reviewer pass it. So no person reads each change at the moment.
- Until January 15, 2027, the owner accepts the option that Claude recommends for new tasks,
  plans and changes to the factory's own rules, and gets a list of them each morning.

Spending money, other projects, an app's first launch, accounts and anything that can't be undone
still need the owner's own yes each time. After an app's first launch, every merge also updates
its website.

Until GitHub's [lock on `main`](merge-rules.md) is on, GitHub shows failed checks but doesn't
block the merge. So merge only when the checks are green.

## When it stops by itself

- **When `main` is broken.** If the tests fail there, the queue opens a pull request that takes
  the bad change out, and starts nothing new until you merge or close it. If it can't find the
  change, it opens a pause issue that says what is wrong. This hasn't happened yet.
- **When it isn't sure.** After two rounds of review without approval, or when something is
  unclear, the task goes back to you with the label `needs-owner`.
- **When a task was cut off five times.** No scheduled run tries it again. The morning summary
  (`factory summary`) lists it every day until you act: type `/run-task` with its number, or split it
  into smaller tasks and close it.
- **At Claude's usage limit.** Finished steps are already on GitHub. [How it
  works](how-it-works.md#why-it-works-this-way) says how it goes on.

## What it costs

- **A Claude subscription.** The factory works with the usage that comes with it, and was
  built with the Pro plan. Usage credits, which cost extra, stay off.
- **Nothing else.** GitHub's free plan is enough, and so is Vercel's free Hobby plan for
  putting an app online. The `factory` program needs only Python and git, and no
  other Python packages.

The factory shares the usage limit with everything else that the owner does with Claude. A run at the
wrong time can leave them without Claude for some hours, so the schedule normally keeps to the night.

## What is in which folder

| Folder or file | What is in it |
| --- | --- |
| [`.claude/agents`](../.claude/agents) | The instructions of each agent |
| [`.claude/skills`](../.claude/skills) | The recipes, such as `/run-task` |
| [`.claude/specialists`](../.claude/specialists) | The know-how of each specialist |
| [`src/software_factory`](../src/software_factory) | The `factory` program |
| [`tests`](../tests) | The tests of that program |
| [`docs`](.) | The guides |
| [`benchmark`](../benchmark) | The tasks and results of the factory's own exam |
| [`examples`](../examples/README.md) | Finished pieces of work that the factory built, such as a database, a chat and a small model |
| [`.github`](../.github) | The forms for issues, and the checks that GitHub runs |
| [`factory.toml`](../factory.toml) | This project's settings: its test command, protected files and lessons for the builder |
| [`schedule.toml`](../schedule.toml) | When the factory may work |
| [`projects.toml`](../projects.toml) | The [projects](projects.md) that it works on |

## Working on the factory itself

Needs Python 3.11 or newer.

A virtual environment is a folder with its own copy of Python's tools, so that what you
install for one project stays apart from your system and other projects.
Create one in your copy of this repo, and activate it, before you install anything.

On a Mac or Linux:

```sh
python3 -m venv .venv
source .venv/bin/activate
```

On Windows, in Command Prompt:

```bat
py -m venv .venv
.venv\Scripts\activate
```

In each new terminal, go to that folder and run the activate line again before you use
`factory`, the tests or `pip`. If a step fails, see
[the help in the install guide](install.md#1-run-the-command).

```sh
pip install -e ".[dev]"
ruff check .
pytest
```

Some tests need more: Node 22 or newer for the web page, and a C compiler such as gcc and Valgrind for
the C example. They are skipped without them. `pytest -rs` shows what was skipped, and why.

When you report a problem, include the output of `factory --version`.

## Common questions

**What does the person do?** The owner sets the goal and the rules, and decides about money, launches and
other projects. Claude agents wrote most of the code and the guides.

**Why not one agent that does everything?** An agent that checks its own work tends to
believe its own explanation. [A separate reviewer](decisions.md#a-separate-reviewer) starts fresh.

**Can it break a project?** It works on its own branches, and a run is told never to merge. That is [an
instruction and not a lock](how-it-works.md#what-is-enforced-and-what-is-only-asked).
