# Decisions and failures

The software factory turns a GitHub issue, a note that describes a task, into finished
work that waits for a yes. [How it works](how-it-works.md) explains the parts, and [What exists, in detail](status.md) says
what works. This page, written on December 26, 2026, explains why it is built this way and
what went wrong.

Claude agents write most of the code. A person, the owner, chooses the tasks, sets the
rules and decides what goes in. Finished work comes as a **pull request**. To **merge** it
is to say yes, which puts it in `main`, the real copy.

The owner has handed over some of those choices for now. Claude may merge finished work
from the project's outline once the tests and the reviewer pass it. Until January 15,
2027, the owner also accepts the option that Claude recommends for changes to the rules
and for new tasks. Spending money, other projects, an app's first launch, accounts and
anything that can't be undone [still need the owner's own yes](using-it.md#what-still-needs-the-owners-yes).

## Decisions

### A separate reviewer

- **Chosen:** A reviewer agent that isn't given the builder's explanation ([#2](https://github.com/SolomonBell/software-factory/pull/2)).
- **Instead of:** A builder that checks itself, or explains its work to the reviewer.
- **Why:** An explanation can make a mistake sound right.
- **Cost:** One more agent for each task. During the sixth run, `factory report` showed
  that review had taken 26% of all working time so far, and building 28% ([#111](https://github.com/SolomonBell/software-factory/pull/111)).

### Code decides the important rules

- **Chosen:** Programs check key rules, and a task may not change the protected files that
  judge the agents ([#2](https://github.com/SolomonBell/software-factory/pull/2)).
- **Instead of:** Only telling the agents the rules.
- **Why:** Agents can misread instructions.
- **Cost:** Normal tasks can't improve those files, so such changes are built outside the
  task list ([#95](https://github.com/SolomonBell/software-factory/pull/95), [#97](https://github.com/SolomonBell/software-factory/pull/97)). Some rules are [still only instructions](how-it-works.md#what-is-enforced-and-what-is-only-asked).

### A person decides what goes in

- **Chosen:** A run of the factory never merges ([#2](https://github.com/SolomonBell/software-factory/pull/2)).
- **Instead of:** Merging by itself when the automated checks pass.
- **Why:** The factory hands over finished work and leaves the yes to a person.
- **Cost:** Finished work can wait. The agents use the owner's GitHub account, so this is
  [an instruction and not a lock](how-it-works.md#why-it-works-this-way).

### The run log is also the lock

- **Chosen:** A log on its own GitHub branch records each run, and shows that one is busy
  ([#9](https://github.com/SolomonBell/software-factory/pull/9)).
- **Instead of:** An extra service, such as a database.
- **Why:** GitHub refuses a change that isn't based on the newest version, so two runs
  can't claim work at once. It's free.
- **Cost:** A run that is cut off can't say so. Another run may take over only after two
  hours of silence. The lock also covers the whole task list.

### One run builds several tasks

- **Chosen:** One run builds several tasks side by side ([#74](https://github.com/SolomonBell/software-factory/pull/74), [#91](https://github.com/SolomonBell/software-factory/pull/91)).
- **Instead of:** Several separate runs.
- **Why:** Separate runs could take the same task or build on a broken `main`.
- **Cost:** It saves time but no Claude usage. Tasks whose plans clash have to wait.

### A lighter model for small tasks

- **Chosen:** A lighter Claude model builds tasks that the plan calls small ([#42](https://github.com/SolomonBell/software-factory/pull/42)).
- **Instead of:** The strongest model for everything.
- **Why:** It may save usage. Planning and review stay on the run's own model, which also
  takes over when the lighter one fails.
- **Cost:** A failed try can cost more than it saves, and nobody has measured yet if this
  saves anything.

### A benchmark from its own old tasks

- **Chosen:** A **benchmark**, a fixed test with a score. The agents redo tasks that the
  factory finished before, and hidden checks judge the result ([#35](https://github.com/SolomonBell/software-factory/pull/35), [#86](https://github.com/SolomonBell/software-factory/pull/86)).
- **Instead of:** Judging by feeling, or inventing a practice app.
- **Why:** The tasks are real, and the checks run the finished command, so a different
  good solution can pass. Two tasks are held back, so that a change can't be made to fit
  them.
- **Cost:** Six tasks are few, so one more or fewer can be luck. A full run uses a lot of
  the weekly allowance. See [the benchmark guide](benchmark.md).

## What failed

### The first test was too easy

- **What happened:** The first benchmark run solved 10 of 10 tasks ([#85](https://github.com/SolomonBell/software-factory/pull/85)).
- **How it was noticed:** The score showed it. A test that everyone passes can't show if
  something gets better.
- **What changed:** Six harder tasks replaced them ([#86](https://github.com/SolomonBell/software-factory/pull/86)), and the factory then solved 5
  of 6 ([#88](https://github.com/SolomonBell/software-factory/pull/88)). The two scores can't be compared.

### The first self-improvement test had no room for a gain

- **What happened:** Before changing its own instructions, the factory let Sonnet, the
  lighter model, do the six tasks. It solved 5 at its first try ([#94](https://github.com/SolomonBell/software-factory/pull/94)).
- **How it was noticed:** The test's own rule said to stop, because a change could hardly
  turn out clearly better.
- **What changed:** The next test used Haiku, the smallest model, which was expected to
  make more mistakes ([#95](https://github.com/SolomonBell/software-factory/pull/95)).

### A rule that the factory wrote for itself made no gain

- **What happened:** The rule was to check every case that a task's words cover, also rare
  ones. Haiku solved 4 of 6 tasks without it and 3 of 6 with it ([#98](https://github.com/SolomonBell/software-factory/pull/98)). One try each can
  be luck, so this doesn't prove that the rule does harm.
- **How it was noticed:** By a comparison fixed before the test.
- **What changed:** The rule was not added, and three unclear points in the test's recipe
  were settled ([#99](https://github.com/SolomonBell/software-factory/pull/99)). No change has raised the score yet.

### Three builders at once didn't happen

- **What happened:** Up to three have been allowed since [#91](https://github.com/SolomonBell/software-factory/pull/91). In the sixth run, tasks 101,
  102 and 103 were planned together. 102 and 103 both changed [the commands guide](commands.md), in
  different sections. So 103 had to wait, and only two were built at once. Tasks 104 and
  105, which came next, were also built one after the other.
- **How it was noticed:** During that run. The run log shows the order.
- **What changed:** That shared guide no longer counts as a clash, unless two plans change
  the same section ([#112](https://github.com/SolomonBell/software-factory/pull/112)). The next
  run built three tasks at once, 116, 117 and 118.

### The check for passwords had gaps

- **What happened:** It missed a quoted password inside a notebook or another JSON data
  file, and didn't read commit messages, the notes saved with each change.
- **How it was noticed:** The security and test checkers, agents that each look for one
  kind of problem, found it.
- **What changed:** Both are found now, with tests that fail without the fix ([#106](https://github.com/SolomonBell/software-factory/pull/106)). The
  check still knows only common formats.

### GitHub ran a branch's code before checking it

- **What happened:** GitHub ran the tests of a **branch**, a separate copy, before the
  safety checks. A test can run any command, so it could have tricked them. Nobody had
  used this.
- **How it was noticed:** The security checker found it in its first check. The
  reviewer then found one more way around, a tag (a named marker) with the same name as
  `main`.
- **What changed:** The checks for passwords and protected files now run first ([#73](https://github.com/SolomonBell/software-factory/pull/73)).
  Later, they moved to a protected file of their own ([#108](https://github.com/SolomonBell/software-factory/pull/108)).

### The review sent task 102 back

- **What happened:** The task was a test for new web apps that finds missing files. The
  first version missed files named in styles, such as a background picture, and in
  `<object>` tags. It also accepted `../style.css`, a link that leaves the project folder,
  although the file didn't exist.
- **How it was noticed:** By the reviewer. Its reasons are in the run log, on the branch
  `claude/factory-log`.
- **What changed:** The stronger model took over from the lighter one and fixed both, and
  the second review approved it ([#109](https://github.com/SolomonBell/software-factory/pull/109)).

### Two good changes broke `main` together

- **What happened:** Two tasks for TestIdea were built at the same time, and each passed its own
  tests and review. One added a test that fails if the README has a certain sentence. The other
  added a sentence like that to the README. With both in `main`, the test failed. Claude had run
  the tests on both together, but merged them without looking at the result.
- **How it was noticed:** By that same trial, a moment too late. The website kept working.
- **What changed:** The sentence was corrected some minutes later. Claude now merges with a script that
  tests the change together with the newest `main` and stops if a test fails. The script isn't part
  of the factory yet.
