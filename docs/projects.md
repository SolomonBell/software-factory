# The list of projects

One factory can work on several projects of the same owner. You list them in one file, and each
scheduled run takes its tasks from all of them.

**You need this page only for two or more projects.** Without the list, the factory works on this
repo only.

Several runs have worked on two projects since December 26, 2026: this repo and TestIdea, a
made-up app that only tests the factory. More than two projects, different priorities and a
paused project were only tried in tests.

## Make the list

1. **[Install the factory](install.md) in the other project.** Leave out the steps for a
   `schedule.toml` and a scheduled task, or switch that task off. Otherwise two factories work on
   the same tasks, and neither knows about the other.
2. **Give Claude access** to that project's repo.
3. **Write a `projects.toml`** in the main folder of this repo, like this one:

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

Then look at the list from that folder:

```sh
factory projects
```

For this example, it prints the projects in the order of work:

```text
owner/software-factory, priority 1, home
owner/website, priority 1
owner/game, priority 2
owner/old-app, priority 1, paused
```

The lowest number comes first, then the name decides. Paused projects come last. If something in
the file is wrong, the command names every problem.

| Setting | What it is |
| --- | --- |
| `name` | The name on GitHub, as `owner/repo`. Required. |
| `priority` | A whole number, 1 or more. Lower numbers go first. Required. |
| `paused` | `true` to set the project aside. Optional. |
| `home` | `true` for this repo, which has the list, the schedule and the run log (the factory's diary). A run needs exactly one. To work only on other projects, also set `paused` for it. |

This `priority` has nothing to do with the one in a project's own `factory.toml`.

## How a run uses the list

A run looks at the open tasks of every project and picks one:

1. The lowest priority number goes first.
2. With the same priority, a project with unfinished work goes first, then the one that the
   factory worked on longest ago.
3. In that project, unfinished work goes first, then the oldest issue.

- **The limits count for all projects together:** the hours, the tasks per night and one run at a
  time.
- **A [pause](using-it.md#using-it) in this repo stops everything.** One in another project stops
  only that project.
- **A project that can't be read is left out.** If it is this repo, the run ends, because a pause
  may be waiting there.

## See what happened

These show this repo only, until you name another project:

```sh
factory report --project owner/game
```

`factory history`, `factory dashboard` and `factory summary` have the same option. For one web
page with all projects, use `factory dashboard --projects --out page.html`.
[The commands page](commands.md#seeing-what-the-factory-does) explains them.

## Sum up every project

`factory summary --projects` writes one message about all projects. It needs their open tasks from
GitHub, so [copy the whole command](commands.md#factory-summary). It only prints, and sends
nothing. There is no record yet that a real morning message used it.

What needs you comes first. For the example list, it could print:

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

- **No news:** nothing to report from the last 24 hours. New tasks may still wait there.
- **Not read:** a project that is missing in the input gets a line under this heading, because
  something may wait there.
- **Paused projects** are left out, unless something there needs you.

A question stays in this message until you answer it.

## Try the choice by hand

A run doesn't need it, but you can test how your priorities work. Say for every project on the
list, also paused ones, how many tasks wait and when the factory last worked on it. `null` means
never:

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

Only the game has a waiting task and isn't paused, so it prints:

```text
owner/game
```

This simple version doesn't know about unfinished work. If there is nothing to do, it prints
`Stop:` and the reason.
