# Software factory

You write a task on GitHub, and a team of Claude agents plans it, builds it, tests it
and reviews it. You get the finished work with an explanation, and decide if it goes in.
It works through the list by itself, on a schedule, with Claude usage that would
otherwise be left over.

The end goal: write an idea in a doc, and get a finished app with little help.

**Where it stands:** the factory builds small, clearly described tasks by itself. By
December 26, 2026, it had built more than 40 tasks for this repo. That day it also built
its first whole app from a written idea: TestIdea, a planner that only tests the factory.
Then it grew TestIdea into a full-size app. That app is online now, at
[testidea.vercel.app](https://testidea.vercel.app).
[What exists today](#what-exists-today) says what works and what doesn't.

<img src="docs/images/testidea.png" width="560" alt="TestIdea on a phone: a list of tasks in groups next to a month view with a number on each day that has tasks">

*TestIdea on a phone. The factory built it from a written idea of less than a page. It is a
made-up planner that only tests the factory, so nobody should rely on it. Its code is in
another repo, which is private.*

**On this page**

- [How a task moves through it](#how-a-task-moves-through-it), and [the specialists](#the-specialists)
- [One real task, step by step](#one-real-task-step-by-step)
- [From an idea to a whole app](#from-an-idea-to-a-whole-app)
- [What exists today](#what-exists-today), and [the numbers so far](#the-numbers-so-far)
- [The parts and how they fit together](#the-parts-and-how-they-fit-together)
- [What keeps it safe](#what-keeps-it-safe), and [what it costs](#what-it-costs)
- [What it can't do](#what-it-cant-do), and [what went wrong](#what-went-wrong)
- [Using it](#using-it), and [common questions](#common-questions)
- [What is in which folder](#what-is-in-which-folder), [guides](#guides) and
  [working on the factory itself](#working-on-the-factory-itself)

## How a task moves through it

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

The planner, the builder and the reviewer are Claude three times, each with its own job. They
don't share a conversation, so the reviewer isn't influenced by what the builder thought. A
schedule starts all of this, and up to three builders can work on different tasks at the same
time.

**The solid lines work today. The dotted lines are new:** they are built and tested, but no
task has used them yet.

### The specialists

A specialist isn't another program or another Claude. It is **a page of know-how for one narrow
kind of work**: what usually goes wrong there, and how to check it. The normal builder reads
it before it starts, and the reviewer gets a list of extra things to try.

For example, take the task "Clean up this spreadsheet of survey answers":

1. The planner reads the task and picks the **data cleaner**.
2. The builder gets its advice, such as "never change the raw file" and "a zip code is a
   text, or it loses its first zero".
3. The reviewer gets its checks, such as "take ten changed rows and compare each with the raw
   file".

If no specialist fits, the normal builder works alone. That is right for most tasks.

For machine learning there is a tool too. It trains [many models and compares
them](docs/experiments.md), so that you can pick the best one.

| | Specialists |
| --- | --- |
| **Built, not used yet** | Data cleaner, table model builder, security hole fixer |
| Planned: data | Data collector, feature maker, chart maker, SQL writer |
| Planned: machine learning | Neural network builder, image model builder, text model builder, model tuner, model checker |
| Planned: security | Login builder, secret keeper, package updater |
| Planned: apps | Page builder, phone layout fixer, accessibility fixer, API builder, database designer, service connector |
| Planned: better code | Test writer, bug hunter, speed fixer, code simplifier |
| Planned: computer science | Algorithm solver, C memory fixer, parallel code builder, network builder, simulation builder |
| Planned: writing | README writer, report writer |

[Specialists](docs/specialists.md) says what each finished one is for and how to add your own.

### Words to know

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

## One real task, step by step

This is [task 117](https://github.com/SolomonBell/software-factory/issues/117), from
December 26, 2026, with the times in Pacific time. The factory built it at the same time as
two others.

1. **The task.** `factory doctor`, a command that checks a project's setup, should notice
   when somebody forgot to put the factory's files on GitHub. The issue lists what "done"
   means in six points, and which files are off limits.
2. **9:02 AM, the plan.** The planner read the code and wrote a short plan on the issue. It
   called the task small, so a lighter Claude model got to build it.
3. **9:07 AM, the build.** The builder wrote the code, its tests and the guide's new part.
4. **9:12 AM, the checks.** The run started all tests itself, and looked for passwords and
   for changes to protected files.
5. **9:15 AM, the review.** The reviewer got the task and a copy of the work, but not the
   builder's explanation. It tried the command in throwaway projects and approved.
6. **9:21 AM, the pull request.** [Pull request 122](https://github.com/SolomonBell/software-factory/pull/122)
   explains in plain words what changed, how each point was checked and one small gap that
   no test guards.
7. **The yes.** It was merged after GitHub had repeated the tests.

Not every task goes this smoothly. For [task 140](https://github.com/SolomonBell/software-factory/issues/140),
the reviewer found private files that the new check never looked at, and sent the work back.
The builder fixed that, and the second review approved it.

## From an idea to a whole app

An idea is an issue too, with the label `idea`. It says in a page or less what the app should
do, who it is for and what is off limits. Then:

1. **The idea planner writes a plan** with steps that build on each other, and up to twelve
   **stories**, such as "Ada adds a task for Friday and sees it under Next 7 days".
2. **The owner approves the plan.** This is the first of two decisions.
3. **The builder does one step after the other.** Each step gets its own review.
4. **A tester uses the finished app like a visitor** and checks every story. The builder
   isn't given the stories and is told not to look at them. That way it doesn't build
   something that only looks right to its own tests.
5. **The owner tries the app and merges it.** Putting it online is a separate yes.

So far this was done twice, both times with TestIdea:

| | First version | Full-size version |
| --- | --- | --- |
| What it is | A list of tasks by day | A planner for a whole semester, with lists, repeating tasks, search and a month view |
| Steps | 7 | 10 |
| Steps that the reviewer sent back | 2, once each | 3, once each |
| Automatic tests at the end | 84 | 261 |
| Hidden stories that passed the first time | 12 of 12 | 12 of 12 |
| Time to build, after the plan was approved | About 50 minutes | About two and a half hours, with a wait of 47 minutes for Claude's usage limit |

In this test, Claude also did the owner's part, with the owner's permission. It made up
both ideas, approved both plans, tried both versions in a browser and merged them. So it
isn't proven yet how well this works with someone's own idea. [From an idea to an
app](docs/ideas.md) explains how to write one.

## What exists today

- **Working** means it has done real work.
- **Built, not tried** means it is finished and tested, but hasn't done its real job yet.
- **Not built** means there is nothing to use yet.

| Phase | Working | Built, not tried | Not built |
| --- | --- | --- | --- |
| **Core factory** | | | |
| 1. Foundation | Task form, project settings, automated tests, check for passwords and keys | [GitHub's lock on `main`](docs/merge-rules.md). It is off, because it's only free for public repos | |
| 2. One task at a time | Planner, builder and reviewer. The reviewer works in a copy, with a check that the real work didn't change meanwhile | | |
| 3. Runs by itself | Schedule, task list, run log. On December 26, 2026, Claude's usage limit stopped a run in the middle of a step. After the reset, Claude woke the same run, which went on by itself and finished that step. The log has a gap of 47 minutes. `factory report` and the dashboard page don't count such a wait as working time. The wait for the owner's answer within a run doesn't count either. Pausing: with a pause issue open, a run stopped at once, although three tasks were waiting | The normal night hours, a new run that takes over from one that never came back | |
| **Proof that it works** | | | |
| 4. Idea to app | Starter projects, a plan from an idea, step-by-step building, and hidden tests by a separate tester. Tried with TestIdea, first as a small app: seven steps, of which the reviewer sent two back once, and then all 12 hidden tests passed. The idea was made up by Claude for this test, and the owner allowed Claude to approve the plan | | |
| 5. Get it online | Pictures in pull requests. Launch with Vercel: TestIdea has been online since December 26, 2026, at [testidea.vercel.app](https://testidea.vercel.app). `factory online`, which compares a website with the project's files after a launch. It found the real website the same as the project, with nothing private on it. After the next merge, the website updated itself | Undoing a bad change (tried on a copy only) | |
| 6. Measure | Report, dashboard page with the merge rate, morning summary, [benchmark](docs/benchmark.md) that scores the factory. Scores on December 25, 2026: 10 of 10 on easy tasks, then 5 of 6 on harder ones. The dashboard page has a chart of these scores and one of the builder's first tries. It can show one project, or every project on one page | | |
| 7. Improve itself | A lighter Claude model for small tasks. If it saves usage isn't known yet. To find out, runs save which model built each task, and `factory report` compares the models' first tries. There are too few tasks with a saved model to compare yet. The [self-improvement test](docs/benchmark.md#improving-itself): it can write itself a new rule, test it and reject it. The one rule it tried didn't raise the score: 3 of 6 tasks, against 4 of 6 without it. That was one try each, so luck can play a part | The end of that test, for a rule that does raise the score: a second round, a check with a bigger model and suggesting the rule to you. Lessons for the builder from what reviews find. The list is still empty | |
| **Bigger and wider** | | | |
| 8. Parallel builders | Up to three builders at once, if their plans don't change the same code. Two worked at once in two runs, and three in the run after that. All three tasks were approved at the first review | | |
| 9. Many projects | One run that takes tasks from every project on [a list](docs/projects.md). There are two on it: this repo and TestIdea. One run built tasks for both. The dashboard can show every project on one page, and one message can sum up all of them. Finished tasks take one line for each project in it | | |
| 10. Checking agents | Agents that look for security, docs, test and package problems, and one that suggests ideas. Commands they use for broken links, `factory` commands and options that don't exist, untested code, and outdated or unsafe packages. Ten suggestions were accepted, and the factory built them | | |
| 11. Setup for others | The copy that is installed in TestIdea's repo built a task by itself, from issue to a reviewed pull request, on December 26, 2026. It used only the `factory` command from this repo | A command that installs the factory in another project, with the forms for tasks, ideas and pauses, updates it, and takes it out again. The update was used once for real, in TestIdea's repo. In TestIdea's repo, the agents loaded too late, so general agents used their instructions. Nobody but Claude has installed it yet | A license that lets others use it |
| 12. Full-size app | A second written idea grew TestIdea into a planner for a whole semester, with lists, repeating tasks, search, a month view and use without internet. It took ten steps, of which the reviewer sent three back once. All 12 hidden tests passed the first time. It is [online](https://testidea.vercel.app). The owner added a task on a phone, and it was still there after closing the page. The rest was only tried in one browser on a computer | | |
| 13. Specialists | | [Know-how for one narrow kind of work](docs/specialists.md). The planner picks up to two specialists for a task, the builder follows them, and the reviewer uses their checks. There are three: for cleaning data, for models that predict from tables, and for closing security holes. No task has used one yet. For machine learning, there are also [tools that search for the best model](docs/experiments.md): they try many settings, record every result and compare the best ones, close ones also repeat by repeat, and the first one with a simple guess that you can mark. You pick the winner. They were tried twice on real public data, with [handwritten digits](examples/digits/README.md) and [the alcohol of a wine](examples/wine/README.md), but not on a graphics card. The mark for the simple guess came later and was only tried in tests | [29 more specialists](#the-specialists), such as for charts, databases, phone layouts and slow code. Machine learning on a real project |

**What comes next,** in this order:

1. Phase 13: the first tasks that use a specialist.
2. Clean up the code and the guides, and make this repo public.
3. Phase 13: more specialists, in small groups.

Phase 7 is done when a change that the factory suggested raises its score. Another test
makes sense once reviews have shown more mistakes to learn from.

Phase 11 waits for a license.

## The numbers so far

From the run log, for this repo only, on December 26, 2026:

- **46 tasks** got a finished pull request, in three days and nine runs. All 46 were merged.
- **34 of the 46** were approved at the first review. The reviewer sent the others back at
  least once.
- **17 minutes** is the average working time for a task. The quickest took 3 minutes and the
  longest 73.
- **One** came back to the owner, because the reviewer had sent it back a third time. The
  factory finished it after the owner allowed one more round.

The tasks were small and clearly described, and Claude wrote most of the descriptions too.
So these numbers say little about vague or big tasks.

`factory dashboard` makes a web page of such numbers from the run log. Its "Back to the
owner" counts only the tasks that still wait there:

<img src="docs/images/dashboard.png" width="640" alt="The dashboard page: 46 tasks with a pull request, 74 percent approved at the first review, finished tasks per day and time per step">

## The parts and how they fit together

**The task list** is the [issues](https://github.com/SolomonBell/software-factory/issues)
page of this repo. Only issues that the owner wrote and gave the label `ready` count.

**The agents** are instructions for Claude, one file each. Every agent starts fresh and
gets only what it needs. So the reviewer can't be talked into anything by the builder.

| Agent | What it does | Changes files |
| --- | --- | --- |
| [Planner](.claude/agents/planner.md) | Writes a short plan, or asks you questions | No |
| [Builder](.claude/agents/builder.md) | Writes the code and its tests | Yes |
| [Reviewer](.claude/agents/reviewer.md) | Tries the result and sends it back if something is wrong | No |
| [Idea planner](.claude/agents/idea-planner.md) | Turns an idea for an app into build steps | No |
| [Tester](.claude/agents/tester.md) | Uses a finished app like a visitor would | No |
| Checkers for [security](.claude/agents/security-checker.md), [docs](.claude/agents/docs-checker.md), [tests](.claude/agents/test-checker.md) and [packages](.claude/agents/package-checker.md) | Each looks for one kind of problem | No |
| [Idea finder](.claude/agents/idea-finder.md) | Suggests the next useful task | No |

"No" is an instruction, because these agents can still run commands. For the reviewer and
the tester there is a check too: they work in a copy, and if the real work changed during
the review, the review doesn't count.

**The specialists** are extra instructions for the builder and the reviewer, each for one
narrow kind of work, such as cleaning data. The planner picks them. [Specialists](docs/specialists.md)
lists them and explains how to add one.

**The skills** are step-by-step recipes that connect the agents. You type them in
Claude Code:

| Skill | What it does |
| --- | --- |
| [`/run-task 12`](.claude/skills/run-task/SKILL.md) | Builds issue 12, from plan to pull request |
| [`/run-queue`](.claude/skills/run-queue/SKILL.md) | Builds every ready issue, up to three at a time |
| [`/run-idea`](.claude/skills/run-idea/SKILL.md) | Builds a small app from an issue with the label `idea` |
| [`/find-work`](.claude/skills/find-work/SKILL.md) | Lets the checkers and the idea finder look, and suggests up to five tasks |
| [`/take-pictures`](.claude/skills/take-pictures/SKILL.md) | Shows a visible change on a phone and a computer |
| [`/undo-change`](.claude/skills/undo-change/SKILL.md) | Finds the change that broke something and suggests taking it out |
| [`/launch-app`](.claude/skills/launch-app/SKILL.md) | Puts a finished web app online after your yes |
| [`/run-experiments`](.claude/skills/run-experiments/SKILL.md) | Plans and runs a search for the best machine learning model, and compares the best ones |
| [`/run-benchmark`](.claude/skills/run-benchmark/SKILL.md) | Scores the factory on six of its own old tasks |
| [`/learn-lessons`](.claude/skills/learn-lessons/SKILL.md) | Looks for mistakes that reviews found in several tasks, and suggests one short lesson for the builder |
| [`/improve-factory`](.claude/skills/improve-factory/SKILL.md) | Adds something to the builder's instructions, and suggests it only if the builder's first try gets clearly better |

**The `factory` program** is ordinary Python code in [`src`](src/software_factory). It
makes the decisions that shouldn't depend on an agent reading its instructions well: which
task is next, if it is time to work, if a protected file was touched, if a password
slipped in. [Commands](docs/commands.md) explains the ones you may want to use. One of
them, `factory doctor`, finds what is wrong with a project's setup, such as factory files
that were never pushed. It hasn't found a real problem in another project yet. Another,
`factory online`, is part of `/launch-app`. It checks after a launch that a website has
the same files as the project and doesn't show private ones. It was used for
TestIdea's launch.

**The schedule** is a Claude scheduled task that starts `/run-queue`. The file
[`schedule.toml`](schedule.toml) says when it may work, and how many tasks it may
build at once. Through January 17, 2027, it works around the clock. After that, it works
from 2 to 7 AM Pacific time. It then starts at most two tasks a night, except on the last
two nights before Claude's weekly limit resets, early on Friday and Saturday. Those have
no limit. `factory report` gives a rough guess of how many tasks fit in an hour of a
run, which helps to choose the nightly limit.

**The run log** remembers what every run did. It is a file on its own branch,
`claude/factory-log`. It also makes sure that only one run works at a time. When a review
sends work back, it keeps the reasons.

**GitHub** keeps everything, and repeats the tests on every pull request.

[How it works](docs/how-it-works.md) follows one task through all of these parts and
explains the design.

## What keeps it safe

- **Nothing goes into `main` without the owner's OK.** Agents may never merge during a
  run. For now, the owner lets Claude merge finished work from the project's outline
  once the tests and the reviewer pass it. Changes to the factory's own rules
  need a yes for each one, and so do new tasks. Until January 15, 2027, the owner accepts
  the option that Claude recommends for such choices, and gets a list of them each
  morning. Spending money, other projects, an app's first launch, accounts and anything
  that can't be undone still need the owner's own yes each time.
- **Agents can't quietly change their own rules.** `factory changes` fails if a branch
  touches a protected file, such as the agents' instructions, the schedule or the
  checks that GitHub runs.
- **Until the lock on `main` is on, GitHub shows failed checks but doesn't block the
  merge.** So merge only when the checks are green.
- **It never spends money.** Apart from a Claude subscription, it only uses things that
  are free.
- **Nothing goes online without a yes** to each app's first launch. After that, every
  merge also updates the website.
- **It stops when `main` is broken.** If the tests fail there, the queue opens a pull
  request that takes the bad change out, and starts nothing new until you merge or close
  it. If it can't find the change, it opens a pause issue that says what is wrong. This
  hasn't happened yet.
- **It stops instead of guessing.** After two rounds of review without approval, or when
  something is unclear, the task goes back to you with the label `needs-owner`.
- **It doesn't try forever.** After five attempts that were cut off, no scheduled run
  tries a task again. The morning summary (`factory summary`) then lists it and says
  what you can do.

Some of these are checked by code, and some are only instructions to an agent.
[How it works](docs/how-it-works.md#what-is-enforced-and-what-is-only-asked) says which.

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

## What it can't do

- **Judge if an idea is good.** It builds what the task says.
- **See how much Claude usage is left.** It works until it is cut off.
- **Guarantee good work.** The reviewer is a Claude agent too, and can miss a mistake that
  the builder made. Hidden tests and a person's look help, but don't remove that risk.
- **Enforce all of its rules.** Some are only instructions to an agent, as
  [How it works](docs/how-it-works.md#what-is-enforced-and-what-is-only-asked) says openly.
- **Improve itself, as far as is known.** It can change its own instructions and test the
  change, but no change has raised its score yet.
- **Work for a team.** It accepts only tasks from the one owner of the repo, and only on
  GitHub.
- **Try an app on a real phone.** It uses a browser on a computer, set to a phone's size.

## What went wrong

[Decisions and failures](docs/decisions.md#what-failed) has the full list. The ones that
taught the most:

- **The first benchmark was too easy.** The factory solved 10 of 10 tasks, which can't show
  if anything gets better. Six harder ones replaced them.
- **A rule that the factory wrote for itself didn't help.** With it, 3 of 6 tasks were
  right, and 4 of 6 without it. So the rule wasn't added.
- **The check for passwords had gaps.** The factory's own security and test agents found
  them, and they are closed now.
- **Three builders at once didn't happen at first.** The rule for which tasks may be built
  together was too strict, and had to be loosened.

## Using it

The [license](LICENSE) doesn't allow others to use the factory yet. This part describes how
the owner uses it.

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

## Common questions

**Does it write code without anyone looking?** A reviewer agent checks every task that the
factory builds, and automatic tests run on every change. No person reads each change at
the moment, because the owner lets Claude merge finished work from the project's outline.
[What keeps it safe](#what-keeps-it-safe) has the exact rules.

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
worked once. If that doesn't happen, a later run is meant to continue from there.

**Can it break a project?** It works on its own branches, and a run is told never to
merge. That is an instruction and not a lock, and Claude may merge finished work for now.
If a merged change breaks something anyway, `/undo-change` finds it and suggests taking it
out.

**Can it work on other projects?** Yes, on every project on [the owner's list](docs/projects.md).
So far that is this repo and TestIdea.

**Is this README up to date?** It should always match what exists. Every change that
alters what the project can do also updates its README, and the reviewer checks that. The
agents are told to do this. No program checks it.

## What is in which folder

| Folder or file | What is in it |
| --- | --- |
| [`.claude/agents`](.claude/agents) | The instructions of each agent |
| [`.claude/skills`](.claude/skills) | The recipes, such as `/run-task` |
| [`.claude/specialists`](.claude/specialists) | The know-how of each specialist |
| [`src/software_factory`](src/software_factory) | The `factory` program |
| [`tests`](tests) | The tests of that program |
| [`docs`](docs) | The guides below |
| [`benchmark`](benchmark) | The tasks and results of the factory's own exam |
| [`examples`](examples) | Two complete searches for a machine learning model, on public data |
| [`.github`](.github) | The forms for issues, and the checks that GitHub runs |
| [`factory.toml`](factory.toml) | This project's settings: its test command, protected files and lessons for the builder |
| [`schedule.toml`](schedule.toml) | When the factory may work |
| [`projects.toml`](projects.toml) | The projects that it works on |

## Guides

| Guide | For |
| --- | --- |
| [How it works](docs/how-it-works.md) | One task from start to finish, and why it is built this way |
| [Decisions and failures](docs/decisions.md) | The choices behind the project, and an honest list of what failed |
| [Commands](docs/commands.md) | The `factory` commands, with examples |
| [Set up the schedule](docs/schedule.md) | Choosing the hours and starting it |
| [From an idea to an app](docs/ideas.md) | Having it build a small app |
| [Putting an app online](docs/launch.md) | The launch steps |
| [Benchmark](docs/benchmark.md) | What a score means and how it is kept honest |
| [Merge rules](docs/merge-rules.md) | GitHub's settings for `main` |
| [The list of projects](docs/projects.md) | Letting it work on several projects |
| [Specialists](docs/specialists.md) | What each one is for, and how to add one |
| [Machine learning experiments](docs/experiments.md) | Searching for the best model |
| [Install in another repo](docs/install.md) | Using it on another project |

## Working on the factory itself

Needs Python 3.11 or newer. The tests of the web page also need Node 22 or newer, and
are skipped without it.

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
[the help in the install guide](docs/install.md#1-run-the-command).

```sh
pip install -e ".[dev]"
ruff check .
pytest
```

When you report a problem, include the output of `factory --version`.

## License

You may read this code, but not copy, change or use it without written permission from
Solomon Bell. The [license](LICENSE) has the exact terms.
