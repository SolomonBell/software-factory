# Install the factory in another repo

The software factory turns a GitHub issue into a pull request. Claude agents plan, build,
test and review the work, and you decide whether to merge it.
[How it works](how-it-works.md) follows one task from start to finish.

**This guide hasn't been followed from start to end in another repo yet.** Claude typed
the Linux commands as written, with small test projects and a stand-in for GitHub, but not
the steps on websites, Windows or a Mac. An installed copy has built one task by itself. Its
agents loaded too late, so general agents followed their instructions. The installed check
on GitHub hasn't been used yet. Start with a project where a mistake doesn't matter.

**What you will have at the end:** a project where you describe a task in a GitHub issue,
and Claude builds it during the hours that you choose.

**What you need:**

- Written permission from Solomon Bell, because the [license](../LICENSE) doesn't
  allow copying or using the factory without it.
- A Claude subscription that includes Claude Code.
- Python 3.11 or newer, and git.
- GitHub's command line program [`gh`](https://cli.github.com), if you use Claude Code on
  your own computer. Claude reads your issues with it. Sign in once with `gh auth login`.
- A GitHub account, and a project with a command that runs its tests. Part 1 can also
  start a new one. The repo must belong to your account, not to an organization, because
  the factory only accepts issues from the repo's owner. Its default branch must be `main`.

**What only the project's owner can do:** get the permission, and in part 2 the secret, the
labels, the rule for `main` and the scheduled task.

Do parts 1 to 3 once for each project. The other parts are for later.

[These words](using-it.md#words-to-know) help. A **terminal** is the window where you type
commands. To **commit** is to save changes in git, and to **push** is to send them to
GitHub. A **label** is a tag on an issue.

## 1. Run the command

Get the factory. While its repo is private, git must be signed in to a GitHub account that
may read it:

```sh
git clone https://github.com/SolomonBell/software-factory
cd software-factory
```

A virtual environment is a folder that keeps what you install for one project apart from
your system and other projects. Create and activate one in that folder.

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
`sudo apt install python3-venv`, and try again. `python3 --version` must show 3.11 or newer.
If it is older, delete the `.venv` folder and use a newer one by name, such as
`python3.13 -m venv .venv`.

**The activation lasts only until you close the terminal.** In each new terminal, go to
the `software-factory` folder and run the activate line again (not the `venv` line)
before you use `factory` or update it. Then you can go to any folder.

Then install the command:

```sh
pip install .
```

Leave the folder, so that your project doesn't end up inside it:

```sh
cd ..
```

**For a new project,** this creates a small Python project, here called `my-app`, and
installs the factory in it:

```sh
factory new my-app
git init -b main my-app
factory install my-app
```

**For a project that you already have,** give its folder and the command that runs its
tests. `path/to/project` stands for your project's folder in this guide. Type its full
path instead, such as `/home/ada/my-app`, which works from every folder. It must be the
main folder of a git repo:

```sh
factory install path/to/project --test "npm test"
```

If it already has a `factory.toml`, leave out `--test`. A valid file is
kept exactly as it is. If it isn't valid, the command says what to fix. `--test` and
`--name "my-app"`, which sets the project's name, only work for a new file.

If files with other content are in the way, nothing is changed at all, and the command lists
them. Rename them, and try again.

The output starts like this:

```text
Wrote 27 files in my-app:
  .claude/agents/builder.md
```

| Files | What they are for |
| --- | --- |
| `factory.toml`, if there is none | How to test the project and what agents must leave alone |
| `.claude/agents/` | The instructions for each agent |
| `.claude/skills/` | The commands you type in Claude Code, such as `/run-task` |
| `.github/ISSUE_TEMPLATE/` | The forms `task.yml`, `idea.yml` and `pause.yml` for new issues |
| `.github/workflows/factory.yml` | Checks every pull request on GitHub |
| `.claude/factory-files.json` | The list of what the command wrote, for a later [update](#update-the-files). Don't edit it |

The command never commits, pushes or contacts GitHub.

Open `factory.toml` and make it fit the project. If the tests need something installed, set
`setup`. `protected_paths` lists what agents must not change. If you had this file before,
make sure that it lists all six, as a new one does: `"factory.toml"`, `"schedule.toml"`,
`".github/**"`, `".claude/**"`, `"**/CLAUDE.md"` and `"**/.mcp.json"`.
Then check that this says `settings are valid`:

```sh
factory check path/to/project
```

## 2. Finish the setup

The command ends with this list. Do the steps in order. If your project isn't on GitHub
yet, first create an [empty repo](https://github.com/new) there, without a README, license
or `.gitignore`.

1. **Add the secret `FACTORY_TOKEN`.** A secret is a value that GitHub keeps hidden,
   here a token, which is a key. The checks need it to download the factory while its repo is
   private. That repo's owner creates a
   [fine-grained token](https://github.com/settings/personal-access-tokens/new) for
   only the `software-factory` repo, with **Contents** set to **Read-only**. In your
   project on GitHub, save it under **Settings > Secrets and variables > Actions** with the
   name `FACTORY_TOKEN`. Never put it in a file. Once that repo is public, you don't need it.
2. **Commit and push.** First add a `schedule.toml` with your hours, as in part 1 of
   [Set up the schedule](schedule.md#1-choose-the-hours). Then look at what is new:

   ```sh
   cd path/to/project
   git status
   ```

   If `.claude/` is missing, take it out of your `.gitignore` first. Add private files, such
   as ones with passwords, to `.gitignore`. Then commit:

   ```sh
   git add --all
   git commit -m "Add the software factory"
   ```

   If git asks who you are, run the two `git config` lines that it shows, with your name
   and email, and commit again. If the repo on GitHub is new, connect it with its address:

   ```sh
   git remote add origin https://github.com/your-name/my-app.git
   ```

   Then push:

   ```sh
   git push -u origin main
   ```

3. **Add the labels** `ready`, `needs-owner`, `pause`, `idea` and `suggestion` under
   **Issues > Labels**. An issue starts only when you add `ready`. The factory adds
   `needs-owner` when it needs you. An open issue with `pause` stops new tasks. `idea` is
   for [a whole small app](ideas.md). `suggestion` marks a task from `/find-work`, which also
   waits for `ready`. The idea and pause forms add their own label, but only if it exists.
4. **Protect `main`.** Under **Settings > Rules > Rulesets**, create a branch ruleset (a
   set of rules) for the default branch. Require a pull request with 0 approvals, and the
   status check `factory`, which GitHub runs on each pull request.
   [Merge rules](merge-rules.md) explains the 0. GitHub doesn't enforce rulesets in private
   repos on its free plan. Don't pay for this. Instead, merge only when the check is green.
5. **Choose the hours.** You did this in step 2. Now check everything:

   ```sh
   factory doctor path/to/project
   ```

   Each line should start with `ok`. If it only can't find `pytest` or another test program,
   that is fine when the project's own virtual environment has it.
6. **Create the scheduled task.** First do [part 3](#3-try-one-task), to watch one
   task. Then create it at
   [claude.ai/code/routines](https://claude.ai/code/routines), as in
   [part 2 of the schedule guide](schedule.md#2-create-the-scheduled-task), with the prompt
   below. Give it access to your project, and to the factory's repo while that is private.
   Keep [usage credits](https://claude.ai/settings/usage) off, because with them on, runs
   continue past your limit and cost money.

   ```text
   Run /run-queue. If the run was started with the text "now", run
   /run-queue now instead.
   ```

## 3. Try one task

Open an issue with the **Factory task** form and add the `ready` label. On your own
computer, check with `gh auth status` that you are logged in. Open your project in Claude
Code and type this, with your issue number:

```text
/run-task 12
```

At the end, there is a pull request for you to read, or a question on the issue.

## Update the files

This keeps your own changes. It was used once for real, in TestIdea, the factory's
test app.

In a new terminal, go to the factory's folder and
[activate the virtual environment](#1-run-the-command) again. Then get the newest factory:

```sh
git pull
git clean -fdX build
pip install .
```

Don't skip the second line. It deletes only the old `build` folder, whose files `pip` would
pack again.

In your project's folder, run `git switch main` and `git pull`, to start from its newest
version. Then update it:

```sh
factory install path/to/project --update
```

It prints, for example:

```text
Replaced with the newest version:
  .claude/skills/take-pictures/SKILL.md

Left as they are, because you changed them or they aren't from the factory:
  .claude/skills/run-task/SKILL.md
```

It can also name files that it added, that stay away because you deleted them, or that the
factory no longer has. Delete those last ones yourself if you don't use them. The list
`.claude/factory-files.json` tells it which files you changed.

To get the improvements in a file that was left, compare it with the one in the factory's
folder and copy what you want. The factory's version of `factory.yml` is
`src/software_factory/checks.yml`. In the recipes `run-task`, `run-queue`, `find-work` and
`run-benchmark`, the sentence about where the `factory` command comes from is different
there on purpose. Don't copy it.

`factory.toml` is never changed by an update. Look through the changes and get them into
`main`. If you protected `main`, that goes through a branch and a pull request:

```sh
cd path/to/project
git switch -C update-factory
git add --all
git commit -m "Update the factory"
git push -u origin update-factory
```

Open the pull request on GitHub, merge it when the check is green, and press
**Delete branch**. The capital `-C` starts the branch afresh next time. If a push is rejected,
the old branch is still on GitHub. Merge or delete it, and push again. In a branch whose name
starts with `claude/factory-`, the check refuses changes to protected files.

In rare cases:

- **Your recipes are from an older version.** They install the `factory` command from
  "this repo", which is wrong in your project, so update before you use this guide's
  prompts. If one of the four recipes above is left as it is and its `SKILL.md` doesn't name
  `https://github.com/SolomonBell/software-factory`, change that sentence to say: use the
  main branch of that repo, cloned into a new folder outside the project.
- **Your `factory.toml` is from an older version.** Agents may be able to change their own
  instructions or hours. If `factory doctor path/to/project` says so, add `".claude/**"`,
  `"**/CLAUDE.md"`, `"**/.mcp.json"` and `"schedule.toml"` to `protected_paths`.
- **Something fails halfway.** The command puts every file back, or says where the old file
  is saved. After a power cut, update again. Then you can delete a leftover
  `.factory-update-...` folder.
- **Your project has no list,** so the update refuses. Run `factory install path/to/project`
  without `--test` and `--name` to add the list. If it names files in the way, rename those,
  install again, and put your own changes back.

## Take it out again

This is tested, but it hasn't been used on a real project yet. Activate the
environment and get your project's newest `main`, as [for an update](#update-the-files).
Then run:

```sh
factory install path/to/project --remove
```

It deletes the files that are still as the factory wrote them, its list and the folders that
this empties. It names them, and then what stays:

```text
Left as they are, because you changed them after the factory wrote them:
  .claude/agents/planner.md
```

- **Files that you changed:** delete them if you don't need them. A `factory.yml`
  that stays still runs on every pull request, so delete it too.
- **Links, and files in a linked folder:** the command never follows a link.
- **`factory.toml` and `schedule.toml`:** your own settings. You can delete them.
- **Everything that isn't on the list.**

The command ends with this list. Do the steps in order.

1. **Stop the scheduled task.** Delete it at
   [claude.ai/code/routines](https://claude.ai/code/routines). If it also works on other
   projects, only take this project out of it.
2. **Take the check out of the rule for `main`.** Under **Settings > Rules > Rulesets**,
   remove the required check `factory`, or delete the whole rule. Otherwise GitHub waits for
   a missing check, and you can't merge.
3. **Commit the deletions.** Look through them and get them into `main` with the
   same lines as [after an update](#update-the-files). Only change the commit message.
4. **Delete the secret `FACTORY_TOKEN`** under **Settings > Secrets and variables >
   Actions**.
5. **Delete the labels** `ready`, `needs-owner`, `pause`, `idea` and `suggestion` under
   **Issues > Labels**, if you don't use them.

In rare cases:

- **Something fails halfway.** The command puts everything back, or says where a file is
  saved. After a power cut, run it again. Once it has finished, or says that there is no
  list, you can delete a leftover `.factory-remove-...` folder.
- **Your project has no list,** so the command refuses. Do what the end of
  [Update the files](#update-the-files) says, then use `--remove`. If the list is damaged,
  restore it from git.
- **You want the factory back.** Rename or delete changed files that stayed, and install
  again, without `--test` if `factory.toml` is still there.

## Limits

- `/run-benchmark` only works in the factory's own repo.
- The checks run on Linux with Python 3.13. If your project needs something else, add
  it to `factory.yml`. After that, an update leaves the file alone.
- Pull requests from forks (other people's copies of your repo) can't read `FACTORY_TOKEN`,
  so their check fails while the factory's repo is private.
