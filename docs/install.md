# Install the factory in another repo

The software factory turns a GitHub issue into a pull request. You describe a piece
of work, and Claude agents plan it, build it, test it and review it. You read the
result and decide whether to merge it. [How it works](how-it-works.md) follows one
task from start to finish.

**No run has been tested in another repo yet.** The command below is tested, but
the factory itself has only worked on its own repo so far. Try it on a project where
a mistake doesn't matter.

You need:

- Written permission from Solomon Bell, because the [license](../LICENSE) doesn't
  allow copying or using the factory without it.
- A Claude subscription that includes Claude Code.
- Python 3.11 or newer, and git.
- A project on GitHub with a command that runs its tests. The repo must belong to your
  own account, not to an organization, because the factory only accepts issues
  that GitHub marks as written by the owner. Its default branch must be `main`.

## 1. Run the command

Get the `factory` command:

```sh
git clone https://github.com/SolomonBell/software-factory
cd software-factory
pip install .
```

Then give it the folder of your project and the command that runs its tests:

```sh
factory install path/to/project --test "npm test"
```

It writes these files, and lists each one:

| Files | What they are for |
| --- | --- |
| `factory.toml` | Tells the agents how to test the project and what to leave alone |
| `.claude/agents/` | The instructions for each agent |
| `.claude/skills/` | The commands you type in Claude Code, such as `/run-task` |
| `.github/ISSUE_TEMPLATE/task.yml` | The form for a new task |
| `.github/workflows/factory.yml` | Checks every pull request on GitHub |

The project gets the folder's name unless you add `--name "my-app"`. The command
never commits, pushes or contacts GitHub.

**If a file is already there** with other content, nothing is changed at all, and the
command lists every file that is in the way. Rename or move those files, then run it
again. A `factory.toml` that you edited counts as other content too.

**If you run it again** when everything is there, it changes nothing and says so.

Open `factory.toml` and make it fit the project. If the project has to install
something before its tests work, set `setup`. Also add `".claude/**"` to
`protected_paths`, so that agents can't change their own instructions. Check the
result with `factory check path/to/project`.

## 2. Finish the setup

The command ends with this list. Do the steps in order.

1. **Add the secret `FACTORY_TOKEN`.** The checks download the factory from its repo.
   While that repo is private, they need a key to read it. Its owner creates a
   [fine-grained token](https://github.com/settings/personal-access-tokens/new) for
   only the `software-factory` repo, with **Contents** set to **Read-only**. In your
   project, save it under **Settings > Secrets and variables > Actions** with the name
   `FACTORY_TOKEN`. Never put it in a file. Once the factory's repo is public, you
   don't need it.
2. **Commit and push.** Look through the new files, commit them and push them to
   `main`. If git doesn't list the files in `.claude`, your `.gitignore` leaves them
   out, so change that first.
3. **Add the labels** `ready`, `needs-owner`, `pause` and `idea` under **Issues >
   Labels**. An issue starts only when you add `ready`. The factory adds `needs-owner`
   when it needs you. An open issue with `pause` stops new tasks. `idea` is for
   [a whole small app](ideas.md).
4. **Protect `main`.** Under **Settings > Rules > Rulesets**, create a branch ruleset
   for the default branch. Require a pull request with 0 approvals, and require the
   status check `factory`. [Merge rules](merge-rules.md) explains why no approval is
   required. GitHub doesn't enforce rulesets in private repos on its free plan. Don't
   pay for this. Instead, merge only when the check is green.
5. **Choose the hours.** Add a `schedule.toml` to your project, as described in
   [Set up the schedule](schedule.md), and push it to `main` too.
6. **Create the scheduled task** at
   [claude.ai/code/routines](https://claude.ai/code/routines), as described in the
   same guide, but use the prompt below. Give the task access to your project, and to
   the factory's repo while that is private. Keep
   [usage credits](https://claude.ai/settings/usage) off, because with them on, runs
   continue past your limit and cost money.

The prompt in the schedule guide is for the factory's own repo. The skills say to
install the `factory` command from "this repo", which is wrong in your project. Use
this prompt instead:

```text
The factory command comes from https://github.com/SolomonBell/software-factory, not
from this repo. Where a skill says to install it from this repo, clone the main branch
of that repo into a new folder outside this one, and run "pip install ." there.
Then run /run-queue. If the run was started with the text "now", run /run-queue now
instead.
```

## 3. Try one task

Before you switch on the schedule, watch one task. Open an issue with the **Factory
task** form and add the `ready` label. Open your project in Claude Code and type this,
with your issue number:

```text
The factory command comes from https://github.com/SolomonBell/software-factory, not
from this repo. Clone its main branch into a new folder outside this one, and run
"pip install ." there. Then run /run-task 12.
```

## Limits

- `/run-benchmark` is installed too, but it only works in the factory's own repo.
- The checks run on Linux with Python 3.13. If your project needs something else, add
  it to `factory.yml`. After that, `factory install` lists the file as different.
- Pull requests from forks can't read `FACTORY_TOKEN`, so their check fails while the
  factory's repo is private.
- There is no command yet that updates the files when the factory changes.
