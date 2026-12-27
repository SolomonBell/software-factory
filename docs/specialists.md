# Specialists for one kind of work

The normal builder can build most things. A specialist gives it extra knowledge for one
narrow kind of work: what usually goes wrong there, and how to check it. Each specialist is
one short file with instructions, and not another program or another Claude model.

They are new. For one of them, the data cleaner, we [compared an old and a new
version](#does-a-longer-page-help). For the others, it isn't known yet if they make the work better.
The table says which ones were used in a real task.

## The list

| Specialist | What it is for | Used in a real task |
| --- | --- | --- |
| [Data cleaner](../.claude/specialists/data-cleaner.md) | Repairs missing values, duplicate rows, mixed formats and impossible numbers in a table | Once, for [a table of penguins](../examples/penguins) |
| [Table model builder](../.claude/specialists/table-model-builder.md) | Trains a model that predicts something from rows and columns, such as a price | Once, for [the sex of a penguin](../examples/penguins) |
| [Security hole fixer](../.claude/specialists/security-hole-fixer.md) | Closes holes that harmful input could use, such as SQL injection | [Once](status.md#13-specialists) |
| [Phone layout fixer](../.claude/specialists/phone-layout-fixer.md) | Makes a web page fit and work on a small screen | [Once](status.md#13-specialists) |
| [Accessibility fixer](../.claude/specialists/accessibility-fixer.md) | Makes a page usable with a keyboard or a screen reader, and with enough contrast | [Once](status.md#13-specialists) |
| [Chart maker](../.claude/specialists/chart-maker.md) | Draws charts that are honest and easy to read | Once, for [a chart of penguins](../examples/penguins) |
| [Test writer](../.claude/specialists/test-writer.md) | Adds tests to code that works but has gaps in its tests | Once, for the factory's own code |
| [Code simplifier](../.claude/specialists/code-simplifier.md) | Makes working code shorter and clearer without changing what it does | Once, for the code of the [dashboard](using-it.md) |
| [Model checker](../.claude/specialists/model-checker.md) | Finds out if the score of a trained model is real, and where it fails | Once, for [the sex of a penguin](../examples/penguins) |
| [Bug hunter](../.claude/specialists/bug-hunter.md) | Finds the cause of a mistake that nobody understands yet, and fixes that | Not yet |
| [Speed fixer](../.claude/specialists/speed-fixer.md) | Makes slow code faster, and proves it with measurements | Not yet |
| [Package updater](../.claude/specialists/package-updater.md) | Moves a project to newer versions of what it uses, or takes out what it doesn't need | Not yet |
| [README writer](../.claude/specialists/readme-writer.md) | Writes a first page or guide that a newcomer can follow | Not yet |
| [Data collector](../.claude/specialists/data-collector.md) | Gets data from a public source, politely and with its license | Not yet |
| [Feature maker](../.claude/specialists/feature-maker.md) | Makes new columns that help a model, without giving away the answer | Not yet |
| [Model tuner](../.claude/specialists/model-tuner.md) | Looks for better settings of a model, and tells luck from progress | Not yet |
| [Page builder](../.claude/specialists/page-builder.md) | Builds a new page with all its states, such as empty, full and broken | Not yet |
| [Report writer](../.claude/specialists/report-writer.md) | Writes up results so that no sentence says more than the numbers | Not yet |
| [SQL writer](../.claude/specialists/sql-writer.md) | Answers a question with a database query that counts nothing twice | Not yet |
| [Database designer](../.claude/specialists/database-designer.md) | Plans tables, and changes them without losing old data | Not yet |
| [API builder](../.claude/specialists/api-builder.md) | Builds the addresses of a server that a page or another program calls | Not yet |
| [Service connector](../.claude/specialists/service-connector.md) | Connects a project to an online service, such as one that sends email | Not yet |
| [Login builder](../.claude/specialists/login-builder.md) | Builds how people sign up and sign in, and what each one may see | Not yet |
| [Secret keeper](../.claude/specialists/secret-keeper.md) | Gets a program's own passwords and keys out of the code, also after a leak | Not yet |
| [Algorithm solver](../.claude/specialists/algorithm-solver.md) | Solves puzzles such as a shortest path or a schedule, and proves the answer on small cases | Not yet |
| [Neural network builder](../.claude/specialists/neural-network-builder.md) | Writes and trains a neural network, and shows if a simpler model does as well | Not yet |
| [Image model builder](../.claude/specialists/image-model-builder.md) | Trains or uses a model that sorts pictures or finds things in them | Not yet |
| [Text model builder](../.claude/specialists/text-model-builder.md) | Trains or uses a model that sorts texts or finds similar ones | Not yet |
| [C memory fixer](../.claude/specialists/c-memory-fixer.md) | Repairs crashes, leaks and other memory mistakes in C and C++ | Not yet |
| [Parallel code builder](../.claude/specialists/parallel-code-builder.md) | Lets a program do several things at once without mixing them up | Not yet |
| [Network builder](../.claude/specialists/network-builder.md) | Builds programs that talk to each other directly, such as a chat server | Not yet |
| [Simulation builder](../.claude/specialists/simulation-builder.md) | Imitates something real, such as a queue or a moving ball, and says how sure the answer is | Not yet |

## Where they fit in

1. **The planner picks.** It reads one line about each specialist, and writes none, one or
   two names in the plan. For most tasks, none is right. For an [idea](ideas.md), the run
   picks for each step.
2. **The builder follows the first part** of the file, next to the task and the plan. If
   they clash, the task and the plan win.
3. **The reviewer uses the second part** as extra checks. It still tries everything else that
   it always tries.
4. **The run log keeps the names.** So later, tasks with and without a specialist can be
   compared. No command does that yet.

The builder and the reviewer also get a few [shared
rules](../.claude/specialists/shared/rules.md) that hold for every specialist, such as looking at
the real data first and proving the result.

You can see the choice in the plan, which is a comment on the task's issue. If you want
another one, say so in the task, such as "Use the data cleaner".

There are still at most three builders at once, however many specialists there are. A
specialist adds about one page to read for the builder and for the reviewer, so it uses a
little more of your Claude plan.

## Skills

A specialist can have skills: step-by-step pages for jobs that only some tasks need, such as
working out what the dates in a table mean. The builder gets only a list of them, with one line
that says when to read each. It opens the ones that its task needs, so the others cost nothing.

A skill is a file in a folder with the specialist's name, such as `data-cleaner/dates.md`:

```text
---
use: A column holds dates.
---

1. The first step
```

Ten specialists have skills so far: the data cleaner, the security hole fixer, the phone layout
fixer, the accessibility fixer, the chart maker, the test writer, the code simplifier, the speed
fixer, the table model builder and the model checker. The other 22 come next.

## Does a longer page help?

The data cleaner was one short page. Before others also got skills and more rules, we compared
the old page with the new one on December 27, 2026. An agent that saw neither made up two messy
tables, with 43 kinds of problems in all, and a hidden list of the right answers. For each version
of the page, four builders each cleaned one of the tables. All of them ran on the same Claude model.

| | Old page | First new page | Final page |
| --- | --- | --- | --- |
| Builders | 4 | 4 | 4 |
| Kinds of problems solved, on average | 99.7 percent | 99.9 percent | 100 percent |
| Surprises that the finished program coped with | 12 of 40 | 27 of 40 | 40 of 40 |
| Lines of code, all four programs together | 1,009 | 1,553 | 2,553 |

- **On the tables themselves, it made no real difference.** Claude already cleans a table well.
- **The next file is where it helps.** We changed one value at a time in a copy of each table, such as
  "ask Tom" as a price, a day that doesn't exist, or a new city. To cope means that the program
  finishes, harms no other row and doesn't write a wrong value.
- **One clear rule did more than many hints.** With the first new page, it depended on the builder. So
  we added a rule that says what has to happen with a surprise.
- **The review was needed.** One program with that rule finished every time, but a single impossible date
  made it empty 246 right ones in other rows. The first test had looked only at the changed value.
  So the rule for dates was corrected, and four other builders tried the final page.
- **It has a price.** The programs have more than twice as many lines as those from the old page.

The final page isn't perfect either. In a further check, the second reviewer changed one birth date
to a day that doesn't exist, and one of the four programs then took two people with the same name and
phone for one. The page now has a rule against that, and clearer steps for finding out if the day or
the month comes first. No builder has tried these two changes yet.

This is a small test, with two made-up tables and two builders for each table and page. Half of the
surprises were known when the page was corrected. The others were new, and the final page's
programs coped with all of those too. It says something about this page, and not about
specialists in general.

## Changing them for one project

This is new, and only tests have tried it so far. You can say to Claude what you want in plain
words, such as "my dates are always month first". These are the places where it goes:

- **A rule or a check** goes in the project's `factory.toml`. The builder gets the `rules`, and
  the reviewer gets the `checks`. There can be ten of each, and each has at most 200 characters.

  ```toml
  [specialists.data-cleaner]
  rules = ["Dates in this project are always month first"]
  checks = ["Every order number has exactly 9 digits"]
  ```

- **`off = true`** in the same place keeps the project from using that specialist.
- **A skill of your own** is a file such as `.specialists/data-cleaner/my-dates.md`. If
  the factory has a skill with the same name, yours takes its place.
- **A specialist of your own** is a file such as `.specialists/tax-helper.md`, in the form
  below. It needs a name that the factory doesn't use.

`factory check` tells you if something is wrong with them. A normal task can't change any of
these files.

**What wins if two of them clash:** first the factory's rules for every builder and reviewer,
such as never spending money. Then the task and its plan, then your changes, then the
specialist, and last the shared rules. An agent reads and follows this order. The checks that
are code, such as those for passwords and protected files, don't depend on it, and nothing here
can switch them off.

## Adding one

Say to Claude what it should be for, as narrow as you can: "cleans data tables" is good, and
"computer science" is too broad. It is a file in `.claude/specialists`, such as
`data-cleaner.md`:

```text
---
name: data-cleaner
use: The task repairs a data file or table. Not for collecting data or training models.
---

## Build

- What the builder should do and avoid

## Review

- What the reviewer should try
```

- **`use` is what the planner decides with.** Say what fits and also what doesn't, so that two
  specialists don't fight over the same task.
- **Leave out what any good builder knows,** such as "write tests". Each line should prevent a
  mistake that is typical for this kind of work.
- **These files are protected.** The factory can't change them in a normal task, because they
  tell agents what to do. Each new one is a pull request for you.

In a project where you [installed the factory](install.md), the specialists come with the
`factory` command.
