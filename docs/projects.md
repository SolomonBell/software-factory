# The list of projects

One factory can work on several projects. List them in a `projects.toml` in the root of
this repo, and one scheduled run takes tasks from all of them. Without that file, it works
on this project only. **One run has worked on two projects so far:** this repo and
TestIdea, a made-up app that only tests the factory.

Before you add a project, [install the factory in it](install.md), so that it has a
`factory.toml`, the task form and the checks. Claude also needs access to its repo.
**Leave out the guide's steps for a `schedule.toml` and a scheduled task,** or switch that
task off if the project already has one. Otherwise two factories work on the same tasks,
and neither knows about the other.

An example:

```toml
[[project]]
name = "owner/software-factory"
priority = 1
home = true

[[project]]
name = "owner/website"
priority = 1

[[project]]
name = "owner/game"
priority = 2

[[project]]
name = "owner/old-app"
priority = 1
paused = true
```

Each `[[project]]` is one project:

| Setting | What it is |
| --- | --- |
| `name` | The name on GitHub, as `owner/repo`. Required. |
| `priority` | A whole number, 1 or more. Lower numbers go first. Required. |
| `paused` | `true` to set the project aside. Optional. |
| `home` | `true` for this repo, the one with the list, the schedule and the run log. The queue needs exactly one. To work only on other projects, also set `paused` for it. |

This priority only orders the list. It is separate from the `priority` in a
project's own `factory.toml`.

## See the order

```sh
factory projects
```

It reads the `projects.toml` in the folder you are in, or in one you name, such as
`factory projects path/to/factory`. For the example above it prints:

```text
owner/software-factory, priority 1, home
owner/website, priority 1
owner/game, priority 2
owner/old-app, priority 1, paused
```

The lowest priority number comes first, and projects with the same number are
ordered by name, ignoring case. Paused projects come last, in the same order among
themselves.

A wrong name or priority, a project listed twice (also with other capital
letters), an unknown setting or a file without any project is refused, with all
problems listed at once. Without the file, the command says that the factory works
on this project only, which is not an error.

## How a run uses the list

A run collects the open issues and pull requests of every project, and gives them to
`factory next --projects`. That picks one task, and writes it down in the run log so that
no other run takes it:

1. The lowest priority number goes first.
2. With the same priority, a project with unfinished work goes first, then the one that
   the factory worked on longest ago.
3. In that project, unfinished work goes first, then the oldest issue.

The schedule, the nightly limit and "one run at a time" count for all projects together. A
[pause](../README.md#using-it) in this repo stops everything, and one in another project
stops only that project. If a project can't be read, the run leaves it out and goes on with
the others.

To see what happened in one project, name it: `factory report --project owner/game`. The
same option works with `factory history`, `factory dashboard` and `factory summary`.
Without it, they show this repo only. To see all projects on one web page, use
`factory dashboard --projects --out page.html`, which
[the commands page](commands.md#seeing-what-the-factory-does) explains. To sum up all projects at once, use
`factory summary --projects`, described next.

## Sum up every project

`factory summary --projects` puts the morning summary of all projects into one message.
It reads the same input as `factory next --projects`: the open issues and pull requests
of each project, by its name. [The commands page](commands.md) shows how to collect them.
It only prints, and sends nothing.

What needs you comes first, for all projects together: a pull request that undoes a
broken change, pull requests ready for your yes, questions, and factory pull requests
open for more than 24 hours. Then come the finished tasks (closed, or no longer labeled
ready), the unfinished ones and those that were given up. Each line names its project.

Finished tasks take one line for each project, so the message stays short on a busy day.
The line says how many there are and names their numbers. With more than 10, it names
the 10 highest numbers, which are the newest tasks, and says how many more there are.
All other tasks have their own line each, however many there are.

Unlike the summary of one project, it lists a question until you answer it, also one
that is older than 24 hours.

For the example list above, it could print:

```text
Ready for your yes:
- owner/software-factory #12: Add a clock https://github.com/owner/software-factory/pull/31

Waiting for an answer:
- owner/website #12: Pick a color

Closed or no longer labeled ready:
- owner/website: 3 tasks (#5, #7, #8)

Unfinished:
- owner/website #9: Fix the menu

No news:
- owner/game
```

- A project without news gets one line under "No news".
- A project from the list that is missing in the input is named under "Not read, so
  something may wait there".
- A paused project is left out unless something there needs you. The old app is paused
  and nothing waits there, so it isn't named.

## Try the choice by hand

`factory projects next` picks the project to work on now. Tell it, for every project
in the list, how many tasks wait and when the factory last worked on it. It reads
this as JSON, a common way to write data as text. For the example above:

```sh
factory projects next <<'END'
[
  {"name": "owner/software-factory", "waiting": 0, "last_worked": null},
  {"name": "owner/website", "waiting": 0, "last_worked": "2026-12-24T03:10:00+00:00"},
  {"name": "owner/game", "waiting": 2, "last_worked": null},
  {"name": "owner/old-app", "waiting": 5, "last_worked": null}
]
END
```

It prints one name. Here this repo and the website have no waiting task and the old app is paused,
so it prints:

```text
owner/game
```

Name a folder after `next` to use the list there, such as
`factory projects next path/to/factory`. Since `next` is now a command, write a
folder that is really called `next` as `./next`.

| Key | What it is |
| --- | --- |
| `name` | The project, as in `projects.toml`. Capital letters don't matter. |
| `waiting` | How many tasks wait: a whole number, 0 or more. |
| `last_worked` | When the factory last worked on it, with a time zone, such as `2026-12-24T03:10:00+00:00`. `null` means never. |

All three keys are required. Paused projects and projects without waiting tasks are
never chosen. From the rest:

1. The lowest priority number goes first.
2. With the same priority, the project that has waited longest since its last work
   goes first. One that was never worked on has waited longest of all.
3. If that is equal too, the order of [the list](#see-the-order) decides.

If there is nothing to do, it prints `Stop:` and the reason, such as
`Stop: no project has a waiting task`. That is not an error.

A project that isn't in `projects.toml` is an error, and so is one in the list that
is missing from the input, even a paused one. Other wrong input is refused too, such
as a missing or unknown key or a project given twice. All problems in the input are
listed at once. Without a `projects.toml`, there is nothing to choose from, which
is an error here.

The command only prints and starts nothing. A run doesn't need it, because it uses
`next --projects` above.
