# Specialists for one kind of work

The normal builder can build most things. A specialist gives it extra knowledge for one
narrow kind of work: what usually goes wrong there, and how to check it. Each specialist is
one short file with instructions, and not another program or another Claude model.

They are new. No task has been built with one yet, and it isn't known if they make the work
better.

## The list

| Specialist | What it is for |
| --- | --- |
| [Data cleaner](../.claude/specialists/data-cleaner.md) | Repairs missing values, duplicate rows, mixed formats and impossible numbers in a table |
| [Table model builder](../.claude/specialists/table-model-builder.md) | Trains a model that predicts something from rows and columns, such as a price |
| [Security hole fixer](../.claude/specialists/security-hole-fixer.md) | Closes holes that harmful input could use, such as SQL injection |

## Planned

These 29 come next, in small groups:

| Kind of work | Specialists |
| --- | --- |
| Data | Data collector, feature maker, chart maker, SQL writer |
| Machine learning | Neural network builder, image model builder, text model builder, model tuner, model checker |
| Security | Login builder, secret keeper, package updater |
| Apps | Page builder, phone layout fixer, accessibility fixer, API builder, database designer, service connector |
| Better code | Test writer, bug hunter, speed fixer, code simplifier |
| Computer science | Algorithm solver, C memory fixer, parallel code builder, network builder, simulation builder |
| Writing | README writer, report writer |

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

You can see the choice in the plan, which is a comment on the task's issue. If you want
another one, say so in the task, such as "Use the data cleaner".

There are still at most three builders at once, however many specialists there are. A
specialist adds about one page to read for the builder and for the reviewer, so it uses a
little more of your Claude plan.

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
`factory` command. A project can't have its own ones yet.
