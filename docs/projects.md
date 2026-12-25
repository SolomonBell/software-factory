# The list of projects

The factory is meant to get one queue for several projects. The first step is a
list of them, in a `projects.toml` in the root of this repo. **The queue does not
use the list yet.** It still works on this project only.

An example:

```toml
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

This priority only orders the list. It is separate from the `priority` in a
project's own `factory.toml`.

## See the order

```sh
factory projects
```

It reads the `projects.toml` in the folder you are in, or in one you name, such as
`factory projects path/to/factory`. For the example above it prints:

```text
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

## Choose the next project

`factory projects next` picks the project to work on now. Tell it, for every project
in the list, how many tasks wait and when the factory last worked on it. It reads
this as JSON, a common way to write data as text. For the example above:

```sh
factory projects next <<'END'
[
  {"name": "owner/website", "waiting": 0, "last_worked": "2026-12-24T03:10:00+00:00"},
  {"name": "owner/game", "waiting": 2, "last_worked": null},
  {"name": "owner/old-app", "waiting": 5, "last_worked": null}
]
END
```

It prints one name. Here the website has no waiting task and the old app is paused,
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

The command only prints: it starts nothing, and the queue doesn't use it yet.
