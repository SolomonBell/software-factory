# From an idea to an app

1. **Make a place for it.** Create an empty GitHub repo. Run `factory new my-app`,
   or `factory new my-app --kind web` for an idea that people use in a browser or
   on a phone. Push the result.
2. **Write the idea.** In a project with the factory
   [installed](install.md), open an issue with the
   [**New idea** form](../.github/ISSUE_TEMPLATE/idea.yml). In a project without
   that form, use [the text below](#without-the-form). The issue needs the labels
   `idea` and `ready`.
3. **Run it.** Type `/run-task 1` in Claude Code, with the issue's number and the
   repo.
4. **Approve the plan.** The factory posts a plan and stops. Edit it if you like,
   then remove the `needs-owner` label and run it again.
5. **Approve the app.** You get one pull request with the whole app.
6. **Put it online,** if it is a web app: [Putting an app online](launch.md).

## Without the form

Open a new issue, copy this text into it, and replace the examples with your own
words:

```markdown
### Goal

A tip calculator for friends who split a restaurant bill on their phones.

### Done means

- I enter the bill and the tip in percent, and see the total
- I enter how many people pay, and see each person's share

### Do not touch

No accounts and no paid services.
```

Keep the three headings exactly as they are, or the factory refuses the issue. Add
the labels `idea` and `ready` by hand.

A project that already has the factory can get the **New idea** form, and the other
forms, with `factory install path/to/project --update`. See
[Update the files](install.md#update-the-files).

## Hidden tests

The plan includes user stories, such as "Ada enters 100 and 20%, and sees 120".
When all steps are built, a separate tester uses the app and checks each story.
The builder isn't shown the stories, so it can't build something that only looks
right to its own tests. If one fails, the builder is told what the app does wrong,
not what was tested.

This is an instruction, not a lock. The stories are on the issue, and the builder
is told not to read it. `factory plan --step 2` prints what the builder gets.

## One approval instead of many

A normal task has its own pull request. The steps of an idea depend on each other,
so waiting for a merge after each one would take a night per step. All steps go on
one branch instead, and each is still tested and reviewed. The result is a bigger
pull request, so judge it by trying the app and reading what the tester saw.
