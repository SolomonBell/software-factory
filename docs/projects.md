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
