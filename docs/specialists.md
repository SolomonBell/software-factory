# Specialists for one kind of work

The normal builder can build most things. A specialist gives it extra knowledge for one
narrow kind of work: what usually goes wrong there, and how to check it. Each specialist is
one short file with instructions, and not another program or another Claude model.

They are new. It isn't known yet if they make the work better. Only for one of them, the data cleaner, was
[an old version compared with a new one](#does-a-longer-page-help).

## The list

The catalog has 37 roles. By December 27, 2026, the original 32 had each done a real task.
Those results predate the expanded checks. The page builder, the chart maker and
the speed fixer were also [picked by the planner](status.md#13-specialists), in tasks that named none.
TestIdea is an app that only tests the factory. Its repo is private, so there is no link to that work.

| Specialist | What it is for | What it did in a real task |
| --- | --- | --- |
| [Data cleaner](../.claude/specialists/data-cleaner.md) | Repairs missing values, duplicate rows, mixed formats and impossible numbers in a table | Cleaned [a table of penguins](../examples/penguins/README.md) ([#177](https://github.com/SolomonBell/software-factory/pull/177)) |
| [Table model builder](../.claude/specialists/table-model-builder.md) | Trains a model that predicts something from rows and columns, such as a price | Trained [a model that guesses the sex of a penguin](../examples/penguins/README.md#can-a-model-tell-the-sex), right for 78 of 85 ([#194](https://github.com/SolomonBell/software-factory/pull/194)) |
| [Security hole fixer](../.claude/specialists/security-hole-fixer.md) | Closes holes that harmful input could use, such as SQL injection | In TestIdea: the browser runs only the app's own files. The reviewer loaded about 100 files with harmful or odd texts, and nothing ran |
| [Phone layout fixer](../.claude/specialists/phone-layout-fixer.md) | Makes a web page fit and work on a small screen | In TestIdea: every screen fits on a small phone, also sideways and with large text. Measured in one browser on a computer |
| [Accessibility fixer](../.claude/specialists/accessibility-fixer.md) | Makes a page usable with a keyboard or a screen reader, and with enough contrast | In TestIdea: the page works with the keyboard alone, after two rounds of repairs. Not tried with a real screen reader |
| [Chart maker](../.claude/specialists/chart-maker.md) | Draws charts that are honest and easy to read | Drew [what sets the penguins apart](../examples/penguins/README.md#what-sets-the-species-apart) ([#192](https://github.com/SolomonBell/software-factory/pull/192)) |
| [Test writer](../.claude/specialists/test-writer.md) | Adds tests to code that works but has gaps in its tests | Added 50 test cases for parts of the factory that no test checked ([#190](https://github.com/SolomonBell/software-factory/pull/190)) |
| [Code simplifier](../.claude/specialists/code-simplifier.md) | Makes working code shorter and clearer without changing what it does | Split the code of the dashboard into two clear files ([#191](https://github.com/SolomonBell/software-factory/pull/191)) |
| [Model checker](../.claude/specialists/model-checker.md) | Finds out if the score of a trained model is real, and where it fails | Checked [the penguin model](../examples/penguins/README.md#can-a-model-tell-the-sex), right for 78 of 85 where the simplest guess got 43 ([#194](https://github.com/SolomonBell/software-factory/pull/194)) |
| [Bug hunter](../.claude/specialists/bug-hunter.md) | Finds the cause of a mistake that nobody understands yet, and fixes that | Found out why [the chat](../examples/chat/README.md) sometimes ended with an error text ([#232](https://github.com/SolomonBell/software-factory/pull/232)) |
| [Speed fixer](../.claude/specialists/speed-fixer.md) | Makes slow code faster, and proves it with measurements | Made the factory's own tests take 24 percent less time. The goal was 25 ([#201](https://github.com/SolomonBell/software-factory/pull/201)) |
| [Package updater](../.claude/specialists/package-updater.md) | Moves a project to newer versions of what it uses, or takes out what it doesn't need | Moved [the penguins example](../examples/penguins/README.md) to newer packages, with exactly the same results ([#230](https://github.com/SolomonBell/software-factory/pull/230)) |
| [README writer](../.claude/specialists/readme-writer.md) | Writes a first page or guide that a newcomer can follow | Shortened two guides by more than a third and corrected claims in them. No beginner has tried them yet ([#203](https://github.com/SolomonBell/software-factory/pull/203)) |
| [Data collector](../.claude/specialists/data-collector.md) | Gets data from a public source, politely and with its license | Collected [4,000 sentences about commands](../examples/command-systems/README.md) ([#233](https://github.com/SolomonBell/software-factory/pull/233)). Before that, it stopped twice, because a source was closed to programs or its terms couldn't be read |
| [Feature maker](../.claude/specialists/feature-maker.md) | Makes new columns that help a model, without giving away the answer | Made six new columns for [a wine model](../examples/wine-columns/README.md). They didn't help more than luck ([#221](https://github.com/SolomonBell/software-factory/pull/221)) |
| [Model tuner](../.claude/specialists/model-tuner.md) | Looks for better settings of a model, and tells luck from progress | Looked for better settings for [a wine model](../examples/wine-columns/README.md). They didn't help more than luck ([#221](https://github.com/SolomonBell/software-factory/pull/221)) |
| [Page builder](../.claude/specialists/page-builder.md) | Builds a new page with all its states, such as empty, full and broken | Built [a web page for a small library](../examples/library-page/README.md) ([#220](https://github.com/SolomonBell/software-factory/pull/220)) |
| [Report writer](../.claude/specialists/report-writer.md) | Writes up results so that no sentence says more than the numbers | Wrote [one page about the penguins](../examples/penguins/report.md), after three corrections ([#216](https://github.com/SolomonBell/software-factory/pull/216)) |
| [SQL writer](../.claude/specialists/sql-writer.md) | Answers a question with a database query that counts nothing twice | Answered three questions about [a small library](../examples/library/README.md) ([#205](https://github.com/SolomonBell/software-factory/pull/205)) |
| [Database designer](../.claude/specialists/database-designer.md) | Plans tables, and changes them without losing old data | Moved the database of [a small library](../examples/library/README.md) to a better structure without losing anything ([#205](https://github.com/SolomonBell/software-factory/pull/205)) |
| [API builder](../.claude/specialists/api-builder.md) | Builds the addresses of a server that a page or another program calls | Built the server behind [the library page](../examples/library-page/README.md) ([#220](https://github.com/SolomonBell/software-factory/pull/220)) |
| [Service connector](../.claude/specialists/service-connector.md) | Connects a project to an online service, such as one that sends email | Asked npm's public list [which packages have a newer version](../examples/newer-versions/README.md) ([#238](https://github.com/SolomonBell/software-factory/pull/238)) |
| [Login builder](../.claude/specialists/login-builder.md) | Builds how people sign up and sign in, and what each one may see | Built [the sign-in for the staff of a small library](../examples/library-login/README.md) ([#235](https://github.com/SolomonBell/software-factory/pull/235)) |
| [Secret keeper](../.claude/specialists/secret-keeper.md) | Gets a program's own passwords and keys out of the code, also after a leak | Kept the key and the accounts of [that sign-in](../examples/library-login/README.md) out of the code and of git ([#235](https://github.com/SolomonBell/software-factory/pull/235)) |
| [Algorithm solver](../.claude/specialists/algorithm-solver.md) | Solves puzzles such as a shortest path or a schedule, and proves the answer on small cases | Planned [a conference](../examples/timetable/README.md) in 6 time slots, and proved that 5 aren't enough ([#210](https://github.com/SolomonBell/software-factory/pull/210)) |
| [Neural network builder](../.claude/specialists/neural-network-builder.md) | Writes and trains a neural network, and shows if a simpler model does as well | Wrote [a network that reads digits](../examples/digit-network/README.md). It isn't better than a simple model ([#215](https://github.com/SolomonBell/software-factory/pull/215)) |
| [Image model builder](../.claude/specialists/image-model-builder.md) | Trains or uses a model that sorts pictures or finds things in them | Worked on [the same network](../examples/digit-network/README.md) ([#215](https://github.com/SolomonBell/software-factory/pull/215)) |
| [Text model builder](../.claude/specialists/text-model-builder.md) | Trains or uses a model that sorts texts or finds similar ones | Trained a model that [guesses which system a command is for](../examples/command-systems/README.md). It is right for 64 of 100 ([#233](https://github.com/SolomonBell/software-factory/pull/233)) |
| [C memory fixer](../.claude/specialists/c-memory-fixer.md) | Repairs crashes, leaks and other memory mistakes in C and C++ | Repaired [a real mistake in an old C library](../examples/c-memory/README.md) ([#231](https://github.com/SolomonBell/software-factory/pull/231)) |
| [Parallel code builder](../.claude/specialists/parallel-code-builder.md) | Lets a program do several things at once without mixing them up | In [a tiny chat](../examples/chat/README.md), tested with 100 people at once, each got every message once and in order ([#217](https://github.com/SolomonBell/software-factory/pull/217)) |
| [Network builder](../.claude/specialists/network-builder.md) | Builds programs that talk to each other directly, such as a chat server | Built the server and the message rules of [the same chat](../examples/chat/README.md) ([#217](https://github.com/SolomonBell/software-factory/pull/217)) |
| [Simulation builder](../.claude/specialists/simulation-builder.md) | Imitates something real, such as a queue or a moving ball, and says how sure the answer is | Imitated [the waiting line of a cafe](../examples/waiting-line/README.md), and says how sure the answer is ([#211](https://github.com/SolomonBell/software-factory/pull/211)) |
| [Reliability engineer](../.claude/specialists/reliability-engineer.md) | Crash recovery and safe retries | [Practice case](../.claude/specialists/reliability-engineer/lost-receipt.md) · No live trial yet |
| [Agent evaluator](../.claude/specialists/agent-evaluator.md) | Paired trials and independent scoring | [Practice case](../.claude/specialists/agent-evaluator/paired-outcomes.md) · No live trial yet |
| [DevOps engineer](../.claude/specialists/devops-engineer.md) | Reproducible builds and CI | [Practice case](../.claude/specialists/devops-engineer/wheel-smoke.md) · No live trial yet |
| [Observability engineer](../.claude/specialists/observability-engineer.md) | Private diagnostics and accurate metrics | [Practice case](../.claude/specialists/observability-engineer/retry-counts.md) · No live trial yet |
| [Time-series specialist](../.claude/specialists/time-series-specialist.md) | Forecasting and chronological validation | [Practice case](../.claude/specialists/time-series-specialist/late-data.md) · No live trial yet |

## Where they fit in

1. **The planner picks.** It reads one line about each specialist, and names none, one or two in the
   plan. For most tasks, none is right. For an [idea](ideas.md), the run picks for each step.
2. **The builder follows the first part** of the file, next to the task and the plan.
3. **The reviewer uses the second part** as extra checks, next to everything that it always tries.
4. **The run log keeps the names,** and [`factory report`](commands.md#factory-report) compares tasks with
   and without a specialist. [The numbers so far](#with-and-without-a-specialist) are too few to say much.

The builder and the reviewer also get a few [shared
rules](../.claude/specialists/shared/rules.md) that hold for every specialist.

You can see the choice in the plan, which is a comment on the task's issue. To choose yourself, say so in
the task, such as "Use the data cleaner". A specialist adds about one page to read for the builder and
for the reviewer, so it uses a little more of your Claude plan.

## With and without a specialist

This is what `factory report` counted on December 27, 2026, for each project by itself:

| Project | Built | Tasks | Approved at the first review | Usual working time |
| --- | --- | --- | --- | --- |
| This repo | with a specialist | 21 | 16 of 21 reviewed | 61 min |
| This repo | without a specialist | 3 | 2 of 3 reviewed | 21 min |
| TestIdea | with a specialist | 6 | 4 of 6 reviewed | 31 min |
| TestIdea | without a specialist | 2 | 2 of 2 reviewed | 60 min |

**This doesn't show if specialists help.** Three tasks and two tasks without one are far too few to
compare. No single specialist has more than two tasks in one project. The planner also picks a specialist
for other kinds of tasks than the rest, and many of these tasks were made to try one out. Older tasks, 53 in
this repo and 3 in TestIdea, are left out, because the log had no entry for specialists yet.

## Skills

A specialist has skills: step-by-step pages for jobs that only some tasks need, such as
working out what the dates in a table mean. They are in a folder with its name in
[`.claude/specialists`](../.claude/specialists). The builder gets only one line about each, and opens the
ones that its task needs. So the others cost nothing. [This guide](your-specialists.md#3-add-a-skill)
shows what one looks like.

## Does a longer page help?

On December 27, 2026, we compared the old, short page of the data cleaner with a new one that has skills
and more rules. An agent that saw neither made up two messy tables, with 43 kinds of problems in all, and
a hidden list of the right answers. For each page, four builders each cleaned one of the tables, on the
same Claude model.

| | Old page | First new page | Final page |
| --- | --- | --- | --- |
| Builders | 4 | 4 | 4 |
| Kinds of problems solved, on average | 99.7 percent | 99.9 percent | 100 percent |
| Surprises that the finished program coped with | 12 of 40 | 27 of 40 | 40 of 40 |
| Lines of code, all four programs together | 1,009 | 1,553 | 2,553 |

- **On the tables themselves, it made no real difference.** Claude already cleans a table well.
- **The next file is where it helps.** We changed one value at a time in a copy of each table, such as
  "ask Tom" as a price. To cope means that the program finishes, harms no other row and doesn't write a
  wrong value.
- **One clear rule did more than many hints.** We added a rule that says what has to happen with a
  surprise.
- **The review was needed.** One program with that rule let a single impossible date empty 246 right ones
  in other rows. The rule was corrected, and four other builders tried the final page.
- **It has a price.** The programs have more than twice as many lines as those from the old page.
- **It isn't perfect.** In a further check, an impossible birth date made one of the four programs take
  two people with the same name and phone for one. The page now has a rule against that, and clearer steps
  for finding out if the day or the month comes first. No builder has tried these two changes yet.

This is a small test, with two made-up tables and two builders for each table and page. Half of the
surprises were known when the page was corrected. It says something about this page, and not about
specialists in general.

## Changing them for one project

You can give any specialist your own rules, checks and skills, switch one off, or write your own.
[Change or add a specialist](your-specialists.md) shows how.
