# Specialists for one kind of work

The normal builder can build most things. A specialist gives it extra knowledge for one
narrow kind of work: what usually goes wrong there, and how to check it. Each specialist is
one short file with instructions, and not another program or another Claude model.

They are new, and it isn't known yet if they make the work better. The table says which ones were
used in a real task.

## The list

| Specialist | What it is for | Used in a real task |
| --- | --- | --- |
| [Data cleaner](../.claude/specialists/data-cleaner.md) | Repairs missing values, duplicate rows, mixed formats and impossible numbers in a table | Once, for [a table of penguins](../examples/penguins) |
| [Table model builder](../.claude/specialists/table-model-builder.md) | Trains a model that predicts something from rows and columns, such as a price | Not yet |
| [Security hole fixer](../.claude/specialists/security-hole-fixer.md) | Closes holes that harmful input could use, such as SQL injection | [Once](status.md#13-specialists) |
| [Phone layout fixer](../.claude/specialists/phone-layout-fixer.md) | Makes a web page fit and work on a small screen | Not yet |
| [Accessibility fixer](../.claude/specialists/accessibility-fixer.md) | Makes a page usable with a keyboard or a screen reader, and with enough contrast | Not yet |
| [Chart maker](../.claude/specialists/chart-maker.md) | Draws charts that are honest and easy to read | Not yet |
| [Test writer](../.claude/specialists/test-writer.md) | Adds tests to code that works but has gaps in its tests | Not yet |
| [Code simplifier](../.claude/specialists/code-simplifier.md) | Makes working code shorter and clearer without changing what it does | Not yet |
| [Model checker](../.claude/specialists/model-checker.md) | Finds out if the score of a trained model is real, and where it fails | Not yet |
| [Bug hunter](../.claude/specialists/bug-hunter.md) | Finds the cause of a mistake that nobody understands yet, and fixes that | Not yet |
| [Speed fixer](../.claude/specialists/speed-fixer.md) | Makes slow code faster, and proves it with measurements | Not yet |
| [Package updater](../.claude/specialists/package-updater.md) | Moves a project to newer versions of what it uses, or takes out what it doesn't need | Not yet |
| [README writer](../.claude/specialists/readme-writer.md) | Writes a first page or guide that a newcomer can follow | Not yet |
| [Data collector](../.claude/specialists/data-collector.md) | Gets data from a public source, politely and with its license | Not yet |
| [Feature maker](../.claude/specialists/feature-maker.md) | Makes new columns that help a model, without giving away the answer | Not yet |
| [Model tuner](../.claude/specialists/model-tuner.md) | Looks for better settings of a model, and tells luck from progress | Not yet |
| [Page builder](../.claude/specialists/page-builder.md) | Builds a new page with all its states, such as empty, full and broken | Not yet |
| [Report writer](../.claude/specialists/report-writer.md) | Writes up results so that no sentence says more than the numbers | Not yet |

## Planned

These 14 come next, in small groups:

| Kind of work | Specialists |
| --- | --- |
| Data | SQL writer |
| Machine learning | Neural network builder, image model builder, text model builder |
| Security | Login builder, secret keeper |
| Apps | API builder, database designer, service connector |
| Computer science | Algorithm solver, C memory fixer, parallel code builder, network builder, simulation builder |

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
