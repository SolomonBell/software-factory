# Decisions and failures

This page explains why the factory is built this way, and what went wrong. It was written on December
26, 2026, and brought up to date on December 27. [How it works](how-it-works.md) explains the parts, and
[these words](using-it.md#words-to-know) help if GitHub is new to you. A number such as #2 links to the
pull request with the details.

## Decisions

### A separate reviewer

- **Chosen:** A reviewer agent that isn't given the builder's explanation ([#2](https://github.com/SolomonBell/software-factory/pull/2)).
- **Instead of:** A builder that checks itself, or explains its work to the reviewer.
- **Why:** An explanation can make a mistake sound right.
- **Cost:** One more agent for each task. By December 27, review had taken 29% of all working time, and
  building 33%.

### Code decides the important rules

- **Chosen:** Programs check key rules, and a task may not change the protected files that
  judge the agents ([#2](https://github.com/SolomonBell/software-factory/pull/2)).
- **Instead of:** Only telling the agents the rules.
- **Why:** Agents can misread instructions.
- **Cost:** Normal tasks can't improve those files, so such changes are built outside the
  task list ([#95](https://github.com/SolomonBell/software-factory/pull/95), [#97](https://github.com/SolomonBell/software-factory/pull/97)). Some rules are [still only
  instructions](how-it-works.md#what-is-enforced-and-what-is-only-asked).

### A person decides what goes in

- **Chosen:** A run of the factory never merges ([#2](https://github.com/SolomonBell/software-factory/pull/2)).
- **Instead of:** Merging by itself when the automated checks pass.
- **Why:** The yes belongs to a person.
- **Cost:** Finished work can wait. For now, the owner [has handed some of these choices to
  Claude](using-it.md#what-still-needs-the-owners-yes). The agents use the owner's GitHub account, so
  the rule is an instruction and [not a lock](merge-rules.md#why-no-approval-is-required).

### The run log is also the lock

- **Chosen:** A log on its own GitHub branch records each run, and shows that one is busy
  ([#9](https://github.com/SolomonBell/software-factory/pull/9)).
- **Instead of:** An extra service, such as a database.
- **Why:** GitHub refuses a change that isn't based on the newest version, so two runs
  can't claim work at once. It's free.
- **Cost:** A run that is cut off can't say so. Another run may take over only after two
  hours of silence. The lock also covers the whole task list.

### One run builds several tasks

- **Chosen:** One run builds up to three tasks side by side ([#74](https://github.com/SolomonBell/software-factory/pull/74), [#91](https://github.com/SolomonBell/software-factory/pull/91)).
- **Instead of:** Several separate runs.
- **Why:** Separate runs could take the same task or build on a broken `main`.
- **Cost:** It saves time but no Claude usage. Tasks whose plans clash have to wait.

### A lighter model for small tasks

- **Chosen:** A lighter Claude model builds tasks that the plan calls small ([#42](https://github.com/SolomonBell/software-factory/pull/42)).
- **Instead of:** The strongest model for everything.
- **Why:** It may save usage. Planning and review stay on the run's own model, which also
  takes over when the lighter one fails.
- **Cost:** A failed try can cost more than it saves. Runs have saved the model of each build since
  [#130](https://github.com/SolomonBell/software-factory/pull/130), but there are too few such tasks yet to say if this saves anything.

### A benchmark from its own old tasks

- **Chosen:** A **benchmark**, a fixed test with a score. The agents redo tasks that the
  factory finished before, and hidden checks judge the result ([#35](https://github.com/SolomonBell/software-factory/pull/35), [#86](https://github.com/SolomonBell/software-factory/pull/86)).
- **Instead of:** Judging by feeling, or inventing a practice app.
- **Why:** The tasks are real, and the checks run the finished command, so a different
  good solution can pass.
- **Cost:** Six tasks are few, so one more or fewer can be luck. A full run uses a lot of
  the weekly allowance. See [the benchmark guide](benchmark.md).

## What failed

### The first test was too easy

- **What happened:** The first benchmark run solved 10 of 10 tasks ([#85](https://github.com/SolomonBell/software-factory/pull/85)). A test that
  everyone passes can't show if something gets better.
- **What changed:** Six harder tasks replaced them ([#86](https://github.com/SolomonBell/software-factory/pull/86)), and the factory then solved 5
  of 6 ([#88](https://github.com/SolomonBell/software-factory/pull/88)). The two scores can't be compared.

### The first self-improvement test had no room for a gain

- **What happened:** Sonnet, the lighter model, solved 5 of the 6 tasks at its first try, before
  anything was changed ([#94](https://github.com/SolomonBell/software-factory/pull/94)).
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

- **What happened:** Tasks 101, 102 and 103 were planned together. 102 and 103 both changed [the
  commands guide](commands.md), in different sections. So 103 had to wait, and only two were built at
  once.
- **How it was noticed:** During that run. The run log shows the order.
- **What changed:** That shared guide no longer counts as a clash, unless two plans change
  the same section ([#112](https://github.com/SolomonBell/software-factory/pull/112)). The next run built three tasks at once.

### The check for passwords had gaps

- **What happened:** It missed a quoted password inside a notebook or another JSON data
  file, and didn't read commit messages, the notes saved with each change.
- **How it was noticed:** The security and test checkers, agents that each look for one
  kind of problem, found it.
- **What changed:** Both are found now, with tests that fail without the fix ([#106](https://github.com/SolomonBell/software-factory/pull/106)). The
  check still knows only common formats.

### GitHub ran a branch's code before checking it

- **What happened:** GitHub ran the tests of a branch before the safety checks. A test can run any
  command, so it could have tricked them. Nobody had used this.
- **How it was noticed:** The security checker found it in its first check. The
  reviewer then found one more way around, a tag (a named marker) with the same name as
  `main`.
- **What changed:** The checks for passwords and protected files now run first ([#73](https://github.com/SolomonBell/software-factory/pull/73)).
  Later, they moved to a protected file of their own ([#108](https://github.com/SolomonBell/software-factory/pull/108)).

### The review sent task 102 back

- **What happened:** The task was a test for new web apps that finds missing files. The
  first version missed files named in styles and in `<object>` tags. It also accepted `../style.css`, a
  link that leaves the project folder, although the file didn't exist.
- **How it was noticed:** By the reviewer. Its reasons are in the run log.
- **What changed:** The stronger model took over from the lighter one and fixed both, and
  the second review approved it ([#109](https://github.com/SolomonBell/software-factory/pull/109)).

### Two good changes broke `main` together

- **What happened:** Two tasks for TestIdea each passed their own tests and review. One added a test that
  fails if the README has a certain sentence. The other added a sentence like that. With both in `main`,
  the test failed. Claude had run the tests on both together, but merged them without looking at the
  result.
- **How it was noticed:** By that same trial, a moment too late. The website kept working.
- **What changed:** The sentence was corrected some minutes later. Claude now merges with a script that
  tests the change together with the newest `main` and stops if a test fails. The script isn't part
  of the factory yet.

### A slow builder was taken for a dead run

- **What happened:** On December 27, one builder measured for more than two and a half hours. A run
  can't write to its log while its builders work. After two silent hours, the next run took it for dead
  and took over its three tasks. The work on them was done twice.
- **How it was noticed:** By the old run, when it wanted to go on. As planned, it stopped without
  changing anything.
- **What changed:** A builder now has the rule to reply within an hour ([#228](https://github.com/SolomonBell/software-factory/pull/228)). Waiting
  longer than two hours was the other way, but then a run that is really dead would block the factory for
  longer. The rule is only an instruction, and it isn't known yet if builders keep to it.
