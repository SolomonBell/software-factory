# Software factory

You write a task on GitHub, and a team of Claude agents plans it, builds it, tests it and
reviews it. You get finished work with an explanation, and decide if it goes in. It works by
itself, on a schedule, with Claude usage that would otherwise be left over. If GitHub is new to
you, [these words](docs/using-it.md#words-to-know) help.

**The goal:** write an idea in a doc, and get a finished app with little help.

**So far,** by December 27, 2026, it has built 73 small tasks for this repo and one whole app from
a written idea. That app is [TestIdea](https://testidea.vercel.app), a planner that only tests
the factory. Nobody should rely on it, and its code is in a private repo.

<img src="docs/images/testidea.png" width="560" alt="TestIdea on a phone: a list of tasks in groups next to a month view with a number on each day that has tasks">

## How it works

```mermaid
flowchart TD
    issue["<b>1. Task list</b><br/>you write what you want"] --> planner["<b>2. Planner</b><br/>writes a short plan"]
    planner --> builder["<b>3. Builder</b><br/>writes the code and its tests"]
    planner -. picks up to two .-> specialists["<b>Specialists</b><br/>know-how for one kind of work"]
    specialists -. how to build it .-> builder
    specialists -. what to check .-> reviewer
    builder --> tests["<b>4. Automatic checks</b><br/>tests, passwords, protected files"]
    tests -- fail --> builder
    tests -- pass --> reviewer["<b>5. Reviewer</b><br/>tries it with fresh eyes"]
    reviewer -- changes needed --> builder
    reviewer -- looks good --> pull["<b>6. Pull request</b><br/>the finished work, explained"]
    pull --> merge["<b>7. Merge</b><br/>you decide"]
```

- **The planner, the builder and the reviewer** are Claude three times, each with its own job.
  They don't share a conversation, so the reviewer isn't influenced by what the builder thought.
- **The automatic checks** are ordinary Python code. Rules that matter shouldn't depend on an
  agent reading its instructions well.
- **A schedule** starts the work, and up to three builders can work at the same time.
- **For a whole app,** you write an idea instead of a task. A planner turns it into steps, and at
  the end a tester uses the app like a visitor would, with checks that the builder isn't given.

The solid lines have done real work many times. The dotted lines are new: only a few
tasks have used them so far.

[How it works](docs/how-it-works.md) follows one task through all the parts.

## The specialists

A specialist is a page of know-how for one narrow kind of work: what usually goes wrong there,
and how to check it. The planner picks up to two for a task. The builder follows the first half
of the page, and the reviewer checks the second. If none fits, the builder works alone.

There are 32, such as a database designer, an accessibility fixer and an algorithm solver. Each has
rules, a list of when to stop, checks for the reviewer, and step-by-step skills that the builder
opens when a task needs them. You can [change them for a project or add your
own](docs/your-specialists.md).

By December 27, 2026, twenty-four have done a real task. The other eight are written and reviewed, but
not tried. You can look at most of what they made:

| Example | What it shows | Built with |
| --- | --- | --- |
| [Penguins](examples/penguins/README.md) | A messy table, cleaned and drawn, a model that guesses the sex of a penguin, and [a one-page report](examples/penguins/report.md) | Data cleaner, chart maker, table model builder, model checker, report writer |
| [Library](examples/library/README.md) | A database, moved to a better structure without losing anything | Database designer, SQL writer |
| [Conference](examples/timetable/README.md) | A plan with as few time slots as possible, and the proof | Algorithm solver |
| [Cafe](examples/waiting-line/README.md) | A waiting line, imitated with one and with two people serving | Simulation builder |
| [Handwritten digits](examples/digit-network/README.md) | A small neural network, which wasn't better than a simple model | Neural network builder, image model builder |
| [Chat](examples/chat/README.md) | A tiny chat between windows on one computer | Network builder, parallel code builder |
| [Library page](examples/library-page/README.md) | The small library in the browser, with a search and the late books | API builder, page builder |
| [Wine](examples/wine-columns/README.md) | Four versions of a small model, and an honest answer: nothing helped more than luck | Feature maker, model tuner |
| [Old C library](examples/c-memory/README.md) | A real memory mistake in C, made visible and repaired | C memory fixer |
| [Commands](examples/command-systems/README.md) | 4,000 sentences about terminal commands, and a small model that guesses which system each one is for. It is right for about 64 of 100 | Data collector, text model builder |

[Specialists](docs/specialists.md) lists all of them, what each one is for, and which ones did a
real task.

## What exists today

**Working** means it has done real work. **Not proven yet** means it is built and tested, but
hasn't done its real job, or not completely.

| Phase | Working | Not proven yet | Not built |
| --- | --- | --- | --- |
| 1. Foundation | Task form, tests, check for passwords | GitHub's lock on `main`, which is only free for public repos | |
| 2. One task at a time | Planner, builder, reviewer | | |
| 3. Runs by itself | Schedule, task list, pausing, going on after Claude's usage limit | A new run that takes over from a dead one | |
| 4. Idea to app | A small app from a written idea | | |
| 5. Get it online | Launch with Vercel | Undoing a bad change | |
| 6. Measure | Report, dashboard, benchmark | | |
| 7. Improve itself | Testing its own new rules, and rejecting one | A rule that makes it better | |
| 8. Parallel builders | Up to three at once | | |
| 9. Many projects | Two projects in one run | | |
| 10. Checking agents | Suggestions for security, docs, tests and packages | | |
| 11. Setup for others | A copy in another repo that built a task by itself | Somebody else installing it | A license for others |
| 12. Full-size app | A planner for a whole semester, built in ten steps | | |
| 13. Specialists | [24 of 32 specialists](docs/specialists.md#the-list), in real tasks | The other eight, a project's own changes to them, and a search for the best machine learning model | Machine learning on a real project |

[What exists, in detail](docs/status.md) has the numbers, the evidence for each phase, and what
comes next.

## What keeps it safe

- **A run never puts its own work into the project.** That takes a separate step afterwards. It
  is the owner's choice. For now, the owner has handed it to Claude for work from the project's
  outline that the tests and the reviewer passed.
- **Agents can't quietly change their own rules.** A check fails if a task touches the agents'
  instructions, the schedule or the checks that GitHub runs.
- **It never spends money.** It uses a Claude subscription and otherwise only free things.
- **Nothing goes online without a yes** to an app's first launch.
- **It stops instead of guessing.** After two rounds of review without approval, or when something
  is unclear, the task goes back to the owner.

Some of these are checked by code, and some are only instructions to an agent. [How it
works](docs/how-it-works.md#what-is-enforced-and-what-is-only-asked) says which.

## What it can't do

- **Guarantee good work.** The reviewer is a Claude agent too, and can miss a mistake.
- **Judge if an idea is good.** It builds what the task says. Claude wrote most of the tasks and
  both ideas for TestIdea, so it isn't proven how well it works with someone's own idea.
- **See how much Claude usage is left.** It works until it is cut off.
- **Improve itself, as far as is known.** No change that it made to its own instructions has
  raised its score yet.
- **Try an app on a real phone.** It uses a browser on a computer, set to a phone's size.
- **Work for a team.** It takes tasks only from the one owner of the repo.

[Decisions and failures](docs/decisions.md) has an honest list of what went wrong.

## Try the program

The [license](LICENSE) lets you read the code, but not copy, change or use it without written
permission from Solomon Bell. The owner starts like this, in a copy made with `git clone`, with
Python 3.11 or newer on a Mac or Linux:

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest            # the tests
factory report    # what the factory built. It reads the log from GitHub
```

[Using the factory](docs/using-it.md) explains the daily use, such as giving it a task or pausing
it, and the setup on Windows.

## Guides

| Guide | For |
| --- | --- |
| [Using the factory](docs/using-it.md) | Giving it work, and what is in which folder |
| [What exists, in detail](docs/status.md) | Every phase, the numbers and what comes next |
| [How it works](docs/how-it-works.md) | One task from start to finish, and the design |
| [Decisions and failures](docs/decisions.md) | Why it is built this way, and what failed |
| [Specialists](docs/specialists.md) | What each one is for, and how they work |
| [Change or add a specialist](docs/your-specialists.md) | Give one your own rules or steps, or write a new one |
| [From an idea to an app](docs/ideas.md) | Having it build an app |
| [Putting an app online](docs/launch.md) | The launch steps |
| [Machine learning experiments](docs/experiments.md) | Searching for the best model |
| [Benchmark](docs/benchmark.md) | What a score means and how it is kept honest |
| [Commands](docs/commands.md) | The `factory` commands, with examples |
| [Install in another repo](docs/install.md) | Using it on another project |
| [The list of projects](docs/projects.md) | Letting it work on several projects |
| [Schedule](docs/schedule.md) and [merge rules](docs/merge-rules.md) | Settings on Claude and GitHub |
