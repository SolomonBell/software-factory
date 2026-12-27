# Change or add a specialist

The factory's [specialists](specialists.md) know what usually goes wrong in one kind of work. They
don't know your project. This guide shows how to tell them.

**The easy way:** tell Claude what you want in plain words, such as "in this project, dates are
always month first, tell the data cleaner". Then send Claude to this guide. The steps below are
what it does, and you can do them yourself.

## Which way fits

| You want | Way | Where it goes |
| --- | --- | --- |
| One more rule or check, in one sentence | [1](#1-add-a-rule-or-a-check) | `factory.toml` |
| Never use one of them here | [2](#2-switch-one-off) | `factory.toml` |
| Steps for a job that comes back, or other steps than the factory's | [3](#3-add-a-skill) | `.specialists/data-cleaner/my-steps.md` |
| Help with a kind of work that has no specialist | [4](#4-add-a-specialist) | `.specialists/my-specialist.md` |

They all belong to one project and change nothing in others.

**What you need:** a project with a `factory.toml`, so with the factory [installed](install.md), and
a terminal in that project's folder with the `factory` command. All these files are protected, so a
normal task can't change them. You put them there yourself, or Claude does it when you ask for it, in
a pull request of its own.

The folder `.specialists` begins with a dot, so many file windows hide it. On a Mac, Command, Shift
and the dot key show it. The files must end with `.md`. Some editors add `.txt` without telling you,
and then `factory check` complains.

## 1. Add a rule or a check

A rule is for the builder, and a check is for the reviewer. Write a check for each rule that matters,
or nobody looks if it was followed.

Open `factory.toml`, and add this at the end:

```toml
[specialists.data-cleaner]
rules = ["Dates in this project are always month first"]
checks = ["Pick five dates and compare them with the original file, month first"]
```

`data-cleaner` is the name of the specialist. `factory specialists` lists all names. There can be ten
rules and ten checks for each, and each has at most 200 characters. For more than that, write a
[skill](#3-add-a-skill).

The line with `[specialists.data-cleaner]` may stand only once in the file. A second rule goes into
the same list, with a comma: `rules = ["The first rule", "The second rule"]`.

A good rule says something that Claude can't see in the files, and that can be right or wrong. "Be
careful with dates" changes nothing.

## 2. Switch one off

This goes at the end of `factory.toml` too, next to what stands there already:

```toml
[specialists.chart-maker]
off = true
```

The planner doesn't see it any more, and a plan that names it is refused.

## 3. Add a skill

A skill is a page with numbered steps. The builder sees one line about it, and opens it only if the
task needs it.

Make the folder `.specialists` in your project, in it a folder with the specialist's name, and in that
a file. This one is `.specialists/data-cleaner/shop-orders.md`:

```text
---
use: The table comes from the shop's order export.
---

1. Leave out the last line. It is the sum, and not an order.
2. An amount in brackets is money that was given back. Make it negative.
3. Take out orders that come twice. Then the sum of all amounts must be the same as in the last
   line. If it isn't, report both sums.
```

- `use` says when to open it, in one line. Name something that the builder can see in the task or
  the file.
- Give each step one thing to do, and end with a way to see if it worked.
- If the factory has a skill with the same file name, yours takes its place. The factory's skills
  are in [`.claude/specialists`](../.claude/specialists) in the factory's own repo, and not in your
  project.

## 4. Add a specialist

First look at [the list](specialists.md#the-list), because a rule or a skill for one that exists is
less work. A new one makes sense for a narrow kind of work with its own typical mistakes: "checks the
sources in a text" is good, and "helps with history" is too broad.

This one is `.specialists/source-checker.md`:

```text
---
name: source-checker
use: The task checks the sources that a text names. Not for writing the text.
---

## Build

- Open each source. A title that sounds right is no proof that it exists.
- Compare the claim with the place in the source, and note the page.
- Mark a claim that no source supports, and don't look for a weaker source that fits.

Stop and say so, instead of guessing, when:

- the text doesn't say which claim belongs to which source

Say in the report how many sources you opened, which ones you couldn't open, and which claims
have none.

## Review

- Open three sources yourself, and compare the claims.
- Look for a claim with a number in it and no source.
```

- **`name`** is the same as the file's name without `.md`, in small letters with `-`.
- **`use`** is all that the planner reads when it picks. Say what fits and what doesn't, so that two
  specialists don't fight over the same task.
- **`## Build`** is for the builder. Each line should prevent a mistake that is typical for this
  work. Leave out what any good builder does anyway, such as "write tests".
- **"Stop"** ends the whole task and asks you. Keep it for what really can't be finished. If there is
  a sensible way to go on, write that as a normal line.
- **"Say in the report"** is what you want to read in the pull request.
- **`## Review`** is for the reviewer: things to try, and not only things to look at.

It can have skills like any other, in `.specialists/source-checker/`.

## 5. See if it works

Do this after each change, in the project's main folder, where `factory.toml` is. In any other folder,
your changes don't show, and a note says so. Put the name of your specialist in place of
`data-cleaner`:

```sh
factory check
factory specialists
factory specialists data-cleaner --for builder
factory specialists data-cleaner --for reviewer
```

1. `factory check` says `settings are valid` and lists them, or it says what is wrong. Repair that
   first, because until then the other commands only repeat it.
2. `factory specialists` lists all that the planner can pick. Yours must be there, and one that you
   switched off must not.
3. The last two show word for word what the builder and the reviewer get. Your rules and checks stand
   at the end, below "From the owner of this project". A skill is one line in the builder's list of
   skills, with its `use` and the place of its file.

Then save the files in git and send them to GitHub. If Claude made a pull request, merge it instead.

```sh
git add factory.toml .specialists
git commit -m "Tell the specialists about this project"
git push
```

The next task uses them.

The planner picks by the `use` line. For the first try, name the specialist in the task's issue, such
as "Use the source checker". The comment with the plan says which one was picked, and so does the pull
request.

If the result isn't what you wanted, change the one line that would have prevented it. A
long page doesn't help more: in [our comparison](specialists.md#does-a-longer-page-help), one
clear rule did more than many hints.

## What wins if two rules clash

1. The factory's rules for every builder and reviewer, such as never spending money.
2. The task and its plan.
3. Your changes for this project.
4. The specialist.
5. The [shared rules](../.claude/specialists/shared/rules.md) for all specialists.

An agent reads and follows this order. The checks that are code, such as those for passwords and
protected files, don't depend on it, and nothing here can switch them off.

## For every project at once

The factory's own specialists are the files in [`.claude/specialists`](../.claude/specialists), in the
same form. A change there reaches each project when its copy of the factory is updated. A normal task
can't change them either. Each change is a pull request for you, and after a new one, add it to
[the list](specialists.md#the-list).
