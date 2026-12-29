# Software factory

You describe a task on GitHub. A team of Claude agents plans it, builds it, tests it and reviews it,
and hands you the finished work with an explanation. It runs by itself on a schedule. The aim is to use
the part of a Claude subscription that would otherwise be left over.

**The goal:** write an idea in a doc, and get a finished app with little help.

**Built with** Python (standard library only), Claude Code agents and skills, and GitHub Actions. New to
GitHub? [These words](docs/using-it.md#words-to-know) help.

<img src="docs/images/testidea.png" width="560" alt="TestIdea on a phone: a list of tasks in groups next to a month view with a number on each day that has tasks">

*[TestIdea](https://testidea.vercel.app), a planner that the factory built from a written idea. It is
online, but only to test the factory, so nobody should rely on it. Claude made up the idea too, and the
code is in a private repo.*

[Private release checklist and project evidence](docs/release-review.md) explains how
to check a local build and reconcile the recorded task counts.

## Who did what

- **Solomon Bell** had the idea, set the goal and decides what the factory may do. That includes the
  many narrow specialists, the hours, the rule to never spend money, and what needs a person's yes.
- **Claude** wrote most of the code and the guides. About half of the changes in this repo were built by
  the factory itself, the others by Claude in a direct conversation.
- **Merging** is the owner's choice. For now, the owner lets Claude merge planned work that the tests and
  the reviewer passed, so no person reads each change first.

## What it has done

By December 27, 2026, three days after the first line of code:

- **80 small tasks** for this repo, each as a pull request with tests and a review. The reviewer sent
  about [one in four](docs/status.md#the-numbers-so-far) back at least once.
- **One app, built twice:** first small, in 7 steps, and then full-size, in 10 more. Each time, it
  passed [12 hidden tests](docs/status.md#the-two-apps-from-an-idea) that the builder wasn't given.
- **At least one task for each of its 32 specialists,** many of them practice. [Fourteen
  examples](examples/README.md) show most of it, from a small database to a known memory mistake in an
  old C library.
- **It also failed.** It wrote itself a new rule, tested it, and threw it away because it didn't help.
  Two good changes broke TestIdea's tests together. [Decisions and failures](docs/decisions.md) tells these
  stories, and why the factory is built this way.

**Start here:** [one real task, step by step](docs/status.md#one-real-task-step-by-step), from the issue
to the merge. It takes two minutes to read.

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

- **Three agents, three conversations.** The reviewer gets the task and a copy of the work, but not the
  builder's explanation. An explanation can make a mistake sound right.
- **Code decides what matters most.** Ordinary Python checks the tests, looks for passwords and refuses
  changes to protected files, because an agent can misread an instruction.
- **Specialists add know-how.** The planner can pick up to two of [32 pages](docs/specialists.md), each
  for one narrow kind of work, such as cleaning a table. The builder gets the typical mistakes, and the
  reviewer gets the checks. You can [change them or add your own](docs/your-specialists.md).
- **It works in parallel.** Up to three builders work at once, each in its own copy.
- **For a whole app,** you write an idea instead of a task. It becomes a plan with steps, and at the end
  a tester uses the app like a visitor would.

The dotted lines are newer. On December 27, 2026, the planner got three tasks that named no specialist. It
picked fitting ones for two of them, and none for the third, because none fits.

[How it works](docs/how-it-works.md) follows one task through all the parts, and shows where to start
in the [code](src/software_factory). The program needs only Python and git, and no other packages.

## What keeps it safe

- **A run never merges its own work.** That is a separate step afterwards.
- **Agents can't quietly change their own rules.** A check fails if a task touches the agents'
  instructions, the schedule or the checks that GitHub runs.
- **It never spends money.** It uses a Claude subscription and otherwise only free things.
- **Nothing goes online without a yes** to an app's first launch.
- **It stops instead of guessing.** If something is unclear, or the reviewer isn't happy after two
  rounds of repairs, the task goes back to the owner.

Code checks some of these, and others are only instructions to an agent. [This
list](docs/how-it-works.md#what-is-enforced-and-what-is-only-asked) says which.

## What works today

The project was planned in 13 phases. **Works** means it has done its job for real. **Not yet** is not
built, or built and tested but without a real job so far. [What exists, in detail](docs/status.md) has the evidence for each line.

| Phase | Works | Not yet |
| --- | --- | --- |
| 1. Foundation | Task form, tests, check for passwords | GitHub's own block for unchecked merges, which is only free for public repos |
| 2. One task at a time | Planner, builder, reviewer | |
| 3. Runs by itself | Schedule, task list, pausing, going on after Claude's usage limit | Taking over from a run that was cut off for good, and the normal night hours |
| 4. Idea to app | A small app from a written idea | |
| 5. Get it online | Launch with Vercel | Undoing a bad change |
| 6. Measure | Report, dashboard, benchmark | |
| 7. Improve itself | Testing a rule that it wrote for itself, and rejecting it | A rule that makes it better, and lessons from its reviews |
| 8. Parallel builders | Up to three at once | |
| 9. Many projects | Two projects in one run | |
| 10. Checking agents | Suggestions for security, docs, tests and packages | |
| 11. Setup for others | A copy in another repo that built a task by itself, and an update of that copy | Somebody else installing it, taking it out of a real project for good, and a license for others |
| 12. Full-size app | A planner for a whole semester | |
| 13. Specialists | [All 32](docs/specialists.md#the-list), each in at least one real task, picks by the planner itself, and a project's own rules for them | Machine learning on a real project |

## What it can't do

- **Guarantee good work.** The reviewer is a Claude agent too, and can miss a mistake.
- **Judge if an idea is good.** Claude wrote most of the tasks and both ideas for TestIdea, so it isn't
  proven how well it works with someone's own idea.
- **See how much Claude usage is left.** It works until it is cut off, and goes on after the reset.
- **Improve itself, as far as is known.** No change that it made to its own instructions has raised its
  score yet.
- **Try an app on a real phone.** It uses a browser on a computer, set to a phone's size.
- **Work for a team.** It takes tasks only from the one owner of the repo.

## Run it (with permission)

The [license](LICENSE) lets you read everything here. To run, copy or change it, you need written
permission from Solomon Bell. Then you need Python 3.11 or newer and git, on a Mac or Linux. [Windows](docs/using-it.md#working-on-the-factory-itself)
has its own lines.

```sh
git clone https://github.com/SolomonBell/software-factory
cd software-factory
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
factory report    # what the factory built, from its log on GitHub
pytest            # over 3,000 tests, about 4 minutes
```

`factory report` prints a table with one line for each task, and compares tasks with and without a
specialist. `pytest` ends with a line that says `passed`.

## Guides

- **Use it:** [daily use](docs/using-it.md), [from an idea to an app](docs/ideas.md), [putting an app
  online](docs/launch.md), [all commands](docs/commands.md)
- **Understand it:** [how it works](docs/how-it-works.md), [decisions and failures](docs/decisions.md),
  [the benchmark](docs/benchmark.md), [what exists, in detail](docs/status.md)
- **Specialists:** [the list](docs/specialists.md), [change or add one](docs/your-specialists.md),
  [examples of their work](examples/README.md), [searching for the best machine learning
  model](docs/experiments.md)
- **Set it up:** [install it in another repo](docs/install.md), [several projects](docs/projects.md),
  [the schedule](docs/schedule.md), [merge rules](docs/merge-rules.md)
