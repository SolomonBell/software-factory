# Install the factory in another repo

The software factory turns a GitHub issue into a pull request. You describe a piece
of work, and Claude agents plan it, build it, test it and review it. You read the
result and decide whether to merge it. [How it works](how-it-works.md) follows one
task from start to finish.

**This guide hasn't been followed from start to end in another repo yet.** Only Claude has
installed the files so far, in the repo of a small test app. There, the installed copy
built one task by itself, up to a reviewed pull request. Its agents loaded too late, so
general agents followed their instructions. The installed check on GitHub hasn't been used
yet. Try it on a project where a mistake doesn't matter.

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
```

A virtual environment is a folder with its own copy of Python's tools, so that what you
install for one project stays apart from your system and other projects.
Create one in that folder, and activate it.

On a Mac or Linux:

```sh
python3 -m venv .venv
source .venv/bin/activate
```

On Windows, in Command Prompt:

```bat
py -m venv .venv
.venv\Scripts\activate
```

If Ubuntu or Debian says that `ensurepip` is not available, run
`sudo apt install python3-venv`, and create the environment again. `python3 --version`
must show 3.11 or newer. If it is older, use a newer one by name, such as
`python3.13 -m venv .venv`. If you already made a `.venv` folder with the older one,
delete it first.

**The activation lasts only until you close the terminal.** In each new terminal, go to
the `software-factory` folder and run the activate line again (not the `venv` line)
before you use `factory` or update it. After that, you can go to any folder.

Then install the command:

```sh
pip install .
```

Then give it the folder of your project. It must be a git repo. If the project has no
`factory.toml` yet, also give the command that runs its tests:

```sh
factory install path/to/project --test "npm test"
```

If the project already has a `factory.toml`, leave out `--test`. Every project made by
[`factory new`](commands.md#starting-a-new-project) has one, so this starts a project
and installs the factory in it:

```sh
factory new my-app
git init -b main my-app
factory install my-app
```

The command writes these files, and lists each one:

| Files | What they are for |
| --- | --- |
| `factory.toml`, if there is none | Tells the agents how to test the project and what to leave alone |
| `.claude/agents/` | The instructions for each agent |
| `.claude/skills/` | The commands you type in Claude Code, such as `/run-task` |
| `.github/ISSUE_TEMPLATE/` | The forms for a task (`task.yml`), an idea (`idea.yml`) and a pause (`pause.yml`) |
| `.github/workflows/factory.yml` | Checks every pull request on GitHub |
| `.claude/factory-files.json` | Remembers what the command wrote, so that a later [update](#update-the-files) can tell which files you changed. Commit it, and don't edit it |

A new `factory.toml` gets the folder's name as the project's name, unless you add
`--name "my-app"`. The command never commits, pushes or contacts GitHub.

**If the project has a `factory.toml`** that is valid, it is kept exactly as it is,
and the command says so. If it isn't valid, the command says why and changes nothing.
Fix the file, then run it again.

**`--test` and `--name` are only for a new `factory.toml`.** If there is one already,
the command refuses them, even if they match the file. The file sets both, and the
command doesn't edit it.

**If another file is already there** with other content, nothing is changed at all, and
the command lists every such file that is in the way. Rename or move those files, then
run it again.

**If you run it again** when everything is there, it changes nothing and says so. Leave
out `--test` and `--name`, because `factory.toml` is there now.

Open `factory.toml` and make it fit the project. If the project has to install
something before its tests work, set `setup`. A new `factory.toml` already stops agents
from changing itself, `.github/`, the hours in `schedule.toml` and their own instructions
in `.claude/`, `CLAUDE.md` and `.mcp.json`. If your file was kept, make sure that its
`protected_paths` lists all six: `"factory.toml"`, `"schedule.toml"`, `".github/**"`,
`".claude/**"`, `"**/CLAUDE.md"` and `"**/.mcp.json"`. Check the result with
`factory check path/to/project`. After the steps below, `factory doctor path/to/project`
also says whether `"schedule.toml"` or one of the last three is missing.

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
3. **Add the labels** `ready`, `needs-owner`, `pause`, `idea` and `suggestion` under
   **Issues > Labels**. An issue starts only when you add `ready`. The factory adds `needs-owner`
   when it needs you. An open issue with `pause` stops new tasks. `idea` is for
   [a whole small app](ideas.md). `suggestion` marks a task that the factory suggests
   with `/find-work`. It starts only when you add `ready` too. The idea and pause forms add
   their own label, but only if it exists in the repo.
4. **Protect `main`.** Under **Settings > Rules > Rulesets**, create a branch ruleset
   for the default branch. Require a pull request with 0 approvals, and require the
   status check `factory`. [Merge rules](merge-rules.md) explains why no approval is
   required. GitHub doesn't enforce rulesets in private repos on its free plan. Don't
   pay for this. Instead, merge only when the check is green.
5. **Choose the hours.** Add a `schedule.toml` to your project, as described in
   [Set up the schedule](schedule.md), and push it to `main` too.
6. **Create the scheduled task** at
   [claude.ai/code/routines](https://claude.ai/code/routines), as described in the
   same guide, with the prompt below. Give the task access to your project, and to
   the factory's repo while that is private. Keep
   [usage credits](https://claude.ai/settings/usage) off, because with them on, runs
   continue past your limit and cost money.

   ```text
   Run /run-queue. If the run was started with the text "now", run
   /run-queue now instead.
   ```

   The installed recipes already say where the `factory` command comes from, so the
   prompt doesn't have to.

## 3. Try one task

Before you switch on the schedule, watch one task. Open an issue with the **Factory
task** form and add the `ready` label. Open your project in Claude Code and type this,
with your issue number:

```text
/run-task 12
```

## Update the files

When the factory gets better, you can bring your project up to date without losing
your own changes. This was used once for real, in the repo of TestIdea, the factory's test app.

In a new terminal, first go to the folder where you cloned the factory and
[activate the virtual environment](#1-run-the-command) again.

Then get the newest factory, in the same folder:

```sh
git pull
git clean -fdX build
pip install .
```

The second line deletes only the `build` folder that `pip` left there last time. Don't
skip it: `pip` would also pack the old files from that folder, so files that the factory
no longer has would still seem to be part of it.

Then give the command the folder of your project:

```sh
factory install path/to/project --update
```

It compares each file with `.claude/factory-files.json`, the list from the install, and
prints what it did in groups:

- **Replaced:** you hadn't changed these files, so they now have the newest version.
  The list itself is here too when it changed.
- **Added:** these files are new in the factory.
- **Left as they are:** you changed these files, or they were never from the factory. An
  update never overwrites them. To get the improvements too, compare your file with the
  one in the factory's folder and copy what you want by hand. The factory's version
  of `factory.yml` is `src/software_factory/checks.yml`. In the recipes `run-task`,
  `run-queue`, `find-work` and `run-benchmark`, the sentence about where the `factory`
  command comes from is different there on purpose. Don't copy that sentence.
- **Not brought back:** you deleted these files, so they stay away.
- **No longer in the factory:** the factory doesn't have these files anymore. The command
  never deletes them. Do that yourself if you don't use them.

`factory.toml` is never changed by an update. The command doesn't use git or contact
GitHub, so look through the changes, commit them and push them to `main` yourself.

**If your recipes are from an older version,** they say to install the `factory` command
from "this repo", which is wrong in your project. Update once before you use the short
prompts in this guide. If `run-task`, `run-queue`, `find-work` or `run-benchmark` is
listed under "Left as they are", open its `SKILL.md` and look for the sentence about
where the `factory` command comes from. If it doesn't name
`https://github.com/SolomonBell/software-factory`, change it by hand, so that it says to
use the main branch of that repo, cloned into a new folder outside the project.

**If your `factory.toml` is from an older version,** agents may be able to change their
own instructions or the hours when they work. Add `".claude/**"`, `"**/CLAUDE.md"`,
`"**/.mcp.json"` and `"schedule.toml"` to `protected_paths` yourself, and push that to `main`. To see whether something is
missing, run `factory doctor path/to/project`.

**If something fails halfway,** the command puts every file back as it was. If it can't
put one back, it tells you where the old file is saved. After a power cut, run the
update again to finish it. You can then delete a leftover folder whose name starts with
`.factory-update-`.

**If your project has no list,** the update refuses, because it can't tell which files
you changed. Run `factory install path/to/project` again, without `--test` and `--name`.
It keeps your `factory.toml`. If all other files are still the same as the factory's,
that only adds the list. Otherwise it names the files that are in the way. Rename those
and install again. Then put your own changes back.

## Take it out again

One command deletes what the install wrote. This is tested, but it hasn't been used on a
real project yet.

In a new terminal, first go to the folder where you cloned the factory and
[activate the virtual environment](#1-run-the-command) again. Then give the command the
folder of your project:

```sh
factory install path/to/project --remove
```

It deletes the files on the list `.claude/factory-files.json` that are still as the
factory wrote them, then the list itself, and the folders that are empty after that. It
prints the name of everything it deleted. These stay:

- **Files that you changed.** The command lists them. Delete them by hand if you don't
  need them. If `factory.yml` is one of them, it still runs on every pull request, so
  delete it too.
- **Links, and files in a linked folder.** The command lists these too, and never
  follows a link.
- **`factory.toml` and `schedule.toml`,** because they hold your own settings. You can
  delete them by hand.
- **Everything that isn't on the list.** The command never touches it.

The command never commits, pushes or contacts GitHub. It ends with this list of what is
left to do. Do the steps in order.

1. **Stop the scheduled task.** Delete it at
   [claude.ai/code/routines](https://claude.ai/code/routines). If it also works on other
   projects, only take this project out of it.
2. **Take the check out of the rule for `main`.** Under **Settings > Rules > Rulesets**,
   open the rule and remove the required check `factory`, or delete the whole rule.
   Otherwise GitHub waits for a check that no longer exists, and no pull request can be
   merged anymore.
3. **Commit the deletions.** Look through them, commit them and get them into `main`.
4. **Delete the secret `FACTORY_TOKEN`** under **Settings > Secrets and variables >
   Actions**.
5. **Delete the labels** `ready`, `needs-owner`, `pause`, `idea` and `suggestion` under
   **Issues > Labels**, if you don't use them.

**If something fails halfway,** the command puts everything back as it was. If it can't
put a file back, it tells you where that file is saved. After a power cut, run the
command again. Once it has finished, you can delete a leftover folder whose name starts
with `.factory-remove-`. If the command says that there is no list anymore, it had
already deleted all its other files too, so you can delete that folder as well.

**If your project has no list,** the command refuses, because it can't tell which files
are the factory's. Do what the last paragraph of [Update the files](#update-the-files)
says, then use `--remove`. If the list is damaged, restore it from git.

**To install the factory again,** run the normal install without `--test`, unless you
deleted `factory.toml`. A changed file that stayed is then in the way, so rename or
delete it first.

## Limits

- `/run-benchmark` is installed too, but it only works in the factory's own repo.
- The checks run on Linux with Python 3.13. If your project needs something else, add
  it to `factory.yml`. After that, an update leaves the file alone, and a normal
  `factory install` lists it as different.
- Pull requests from forks can't read `FACTORY_TOKEN`, so their check fails while the
  factory's repo is private.
