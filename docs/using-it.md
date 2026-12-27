# Using the factory

This page is for the owner. The [license](../LICENSE) doesn't allow others to use the factory yet.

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
with the label `suggestion`. Add `ready` to accept one, or close it to say no. Nothing is
built until you accept it.

**Answer when a task comes back.** If the factory needs you, it writes a comment on the
issue and adds the label `needs-owner`. Answer in a comment on the same issue. Keep the
label `ready` and remove `needs-owner`. The next scheduled run then goes on with it.
Until you remove the label, no run starts the task.

**Look at the result.** Read the pull request, and merge it if you're happy. If you
don't want it, close both the pull request and its issue. If a run of the queue opened the
pull request and you close only that, the queue doesn't build the task again by itself.
For another try, write in a comment on the issue what should be different. Keep the issue
open with the label `ready`, and type `/run-task 12` in Claude Code with your issue
number. It is told to go on from the earlier work.

**Pause it.** Open an issue with the **Pause the factory** form. You can give a date,
such as the end of exams, or close the issue to go on.

**See what it did.** These work in a terminal, once the program is
[installed](#working-on-the-factory-itself):

```sh
factory report                      # task results and times, and each model's first tries
factory dashboard --out page.html   # a web page with time per step, mistakes and benchmark scores
factory dashboard --pulls pulls.json --out page.html   # with the merge rate, see docs/commands.md
factory dashboard --projects --out all.html   # every project on one page
factory history 12                  # every step of one task
factory schedule                    # when it may work next
```

## What still needs the owner's yes

An agent may never merge during a run. For now, the owner has handed over two things:

- Claude may merge finished work from the project's outline, outside the runs, once the tests and
  the reviewer pass it.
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
  (`factory summary`) lists it and says what you can do.

## What it costs

- **A Claude subscription.** The factory works with the usage that comes with it, and was
  built with the Pro plan. Usage credits, which cost extra, stay off. At the usage limit it
  has to wait.
- **Nothing else.** GitHub's free plan is enough, and so is Vercel's free Hobby plan for
  putting an app online. The `factory` program needs only Python and git, and no
  other Python packages.

The factory shares the usage limit with everything else that the owner does with Claude. So
a run while the owner is working can leave them without Claude for some hours. That is
why the schedule normally keeps to the night.

## The parts

**The task list** is the [issues](https://github.com/SolomonBell/software-factory/issues)
page of this repo. Only issues that the owner wrote and gave the label `ready` count.

**The agents** are instructions for Claude, one file each. Every agent starts fresh and
gets only what it needs. So the reviewer can't be talked into anything by the builder.

| Agent | What it does | Changes files |
| --- | --- | --- |
| [Planner](../.claude/agents/planner.md) | Writes a short plan, or asks you questions | No |
| [Builder](../.claude/agents/builder.md) | Writes the code and its tests | Yes |
| [Reviewer](../.claude/agents/reviewer.md) | Tries the result and sends it back if something is wrong | No |
| [Idea planner](../.claude/agents/idea-planner.md) | Turns an idea for an app into build steps | No |
| [Tester](../.claude/agents/tester.md) | Uses a finished app like a visitor would | No |
| Checkers for [security](../.claude/agents/security-checker.md), [docs](../.claude/agents/docs-checker.md), [tests](../.claude/agents/test-checker.md) and [packages](../.claude/agents/package-checker.md) | Each looks for one kind of problem | No |
| [Idea finder](../.claude/agents/idea-finder.md) | Suggests the next useful task | No |

"No" is an instruction, because these agents can still run commands. For the reviewer and
the tester there is a check too: they work in a copy, and if the real work changed during
the review, the review doesn't count.

**The specialists** are extra instructions for the builder and the reviewer, each for one
narrow kind of work, such as cleaning data. The planner picks them. [Specialists](specialists.md)
lists them and explains how to add one.

**The skills** are step-by-step recipes that connect the agents. You type them in
Claude Code:

| Skill | What it does |
| --- | --- |
| [`/run-task 12`](../.claude/skills/run-task/SKILL.md) | Builds issue 12, from plan to pull request |
| [`/run-queue`](../.claude/skills/run-queue/SKILL.md) | Builds every ready issue, up to three at a time |
| [`/run-idea`](../.claude/skills/run-idea/SKILL.md) | Builds a small app from an issue with the label `idea` |
| [`/find-work`](../.claude/skills/find-work/SKILL.md) | Lets the checkers and the idea finder look, and suggests up to five tasks |
| [`/take-pictures`](../.claude/skills/take-pictures/SKILL.md) | Takes pictures of a visible change, in the sizes of a phone and a computer |
| [`/undo-change`](../.claude/skills/undo-change/SKILL.md) | Finds the change that broke something and suggests taking it out |
| [`/launch-app`](../.claude/skills/launch-app/SKILL.md) | Puts a finished web app online after your yes |
| [`/run-experiments`](../.claude/skills/run-experiments/SKILL.md) | Plans and runs a search for the best machine learning model, and compares the best ones |
| [`/run-benchmark`](../.claude/skills/run-benchmark/SKILL.md) | Scores the factory on six of its own old tasks |
| [`/learn-lessons`](../.claude/skills/learn-lessons/SKILL.md) | Looks for mistakes that reviews found in several tasks, and suggests one short lesson for the builder |
| [`/improve-factory`](../.claude/skills/improve-factory/SKILL.md) | Adds something to the builder's instructions, and suggests it only if the builder's first try gets clearly better |

**The `factory` program** is ordinary Python code in [`src`](../src/software_factory). It
makes the decisions that shouldn't depend on an agent reading its instructions well: which
task is next, if it is time to work, if a protected file was touched, if a password
slipped in. [Commands](commands.md) explains the ones you may want to use. One of
them, `factory doctor`, finds what is wrong with a project's setup, such as factory files
that were never pushed. It hasn't found a real problem in another project yet. Another,
`factory online`, is part of `/launch-app`. It checks after a launch that a website has
the same files as the project and doesn't show private ones. It was used for
TestIdea's launch.

**The schedule** is a Claude scheduled task that starts `/run-queue`. The file
[`schedule.toml`](../schedule.toml) says when it may work, and how many tasks it may
build at once. Through January 17, 2027, it works around the clock. After that, it works
from 2 to 7 AM Pacific time. It then starts at most two tasks a night, except on the last
two nights before Claude's weekly limit resets, early on Friday and Saturday. Those have
no limit. `factory report` gives a rough guess of how many tasks fit in an hour of a
run, which helps to choose the nightly limit.

**The run log** remembers what every run did. It is a file on its own branch,
`claude/factory-log`. It also makes sure that only one run works at a time. When a review
sends work back, it keeps the reasons.

**GitHub** keeps everything, and repeats the tests on every pull request.

[How it works](how-it-works.md) follows one task through all of these parts and
explains the design.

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
| [`examples`](../examples) | Two complete searches for a machine learning model, and the cleaning of a messy table, all on public data |
| [`examples/library`](../examples/library) | The made-up database of a small library, and three questions to it |
| [`examples/timetable`](../examples/timetable) | A made-up conference, planned with as few time slots as possible |
| [`examples/waiting-line`](../examples/waiting-line) | The waiting line of a made-up cafe, imitated with one and with two people serving |
| [`examples/digit-network`](../examples/digit-network) | A small neural network that reads handwritten digits, next to a simpler model |
| [`examples/chat`](../examples/chat) | A tiny chat between several windows on one computer, with its own server |
| [`examples/library-page`](../examples/library-page) | A web page for the made-up library, with its own small server and API |
| [`examples/wine-columns`](../examples/wine-columns) | Four versions of a small wine model, and whether new columns or better settings help more than luck |
| [`examples/c-memory`](../examples/c-memory) | A real memory mistake in an old C library, its repair, and how to see both |
| [`examples/command-systems`](../examples/command-systems) | One sentence each about 4,000 terminal commands, and a small model that guesses which system a command is for |
| [`.github`](../.github) | The forms for issues, and the checks that GitHub runs |
| [`factory.toml`](../factory.toml) | This project's settings: its test command, protected files and lessons for the builder |
| [`schedule.toml`](../schedule.toml) | When the factory may work |
| [`projects.toml`](../projects.toml) | The projects that it works on |

## Working on the factory itself

Needs Python 3.11 or newer. The tests of the web page also need Node 22 or newer, and
are skipped without it. Some tests of the C example need a C compiler such as gcc, and one also
needs Valgrind. They are skipped without them. `pytest -rs` shows what was skipped, and why.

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

When you report a problem, include the output of `factory --version`.

## Common questions

**Does it write code without anyone looking?** A reviewer agent checks every task that the
factory builds, and automatic tests run on every change. No person reads each change at
the moment, because the owner lets Claude merge finished work from the project's outline.
[What still needs the owner's yes](#what-still-needs-the-owners-yes) has the exact rules.

**What does the person do, then?** The owner sets the goal and the rules, and decides
about money, launches and other projects. Choosing tasks, approving plans and merging are
the owner's choices too. For now, the owner lets Claude merge finished work, and until
January 15, 2027, also accepts what Claude recommends for new tasks and plans. Claude
agents wrote most of the code and the guides.

**Why not one agent that does everything?** An agent that checks its own work tends to
believe its own explanation. The reviewer starts fresh, isn't told what the builder says and
has to try the result.

**What happens when Claude's usage limit is reached?** The run stops where it is. Finished
steps are already on GitHub. Claude can wake the same run after the limit's reset, which has
worked twice. If that doesn't happen, a later run is meant to continue from there.

**Can it break a project?** It works on its own branches, and a run is told never to
merge. That is an instruction and not a lock, and Claude may merge finished work for now.
If a merged change breaks something anyway, `/undo-change` finds it and suggests taking it
out.
