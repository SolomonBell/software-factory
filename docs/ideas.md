# From an idea to an app

1. **Make a place for it.** Create an empty GitHub repo. Run `factory new my-app`,
   or `factory new my-app --kind web` for an idea that people use in a browser or
   on a phone. Push the result.
2. **Write the idea.** Open an issue in that repo with the headings Goal, Done
   means and Do not touch, as in the [idea form](../.github/ISSUE_TEMPLATE/idea.yml).
   Add the labels `idea` and `ready`.
3. **Run it.** Type `/run-task 1` in Claude Code, with the issue's number and the
   repo.
4. **Approve the plan.** The factory posts a plan and stops. Edit it if you like,
   then remove the `needs-owner` label and run it again.
5. **Approve the app.** You get one pull request with the whole app.
6. **Put it online,** if it is a web app: [Putting an app online](launch.md).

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
