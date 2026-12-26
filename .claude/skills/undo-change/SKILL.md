---
name: undo-change
description: Proposes undoing a merged change that broke something, with a test that catches the problem. Use when the owner says a merged change broke something, or when run-task finds that the tests fail on main.
---

# Undo a change

A merged change broke something. You propose going back to how it was, so that
main works again. Fixing the change comes later, as a normal task.

You need the project's repo and either a description of what is broken or the
failing test. The pull request that caused it helps, but you can find it yourself.
Below, P is the number of that pull request.

**Never merge the undo yourself, never close a pull request, and never push to
main.** The owner decides.

If you have a run name, you came here from task N. Keep recording under N: `plan`
before steps 2 and 3, `build` before steps 4 and 5, `check` and `review` in step 6,
and `publish` right before every push, issue or pull request. If recording fails
because you are not working on the task any more, stop at once. Never record
`pull-request` or `needs-owner`: they would mean that task N itself was done or
waiting.

## Steps

1. **See the problem yourself** on the newest main. If the tests failed, run them
   once more in a fresh environment. If they pass now, go back to the task you came from.
2. **Find the change.** Write a check outside the project that fails now and passed
   before. A failing test can be the check. Try it on the commit just before the
   change you suspect, and on the change itself. If you suspect none, take a commit
   where the check passes and use `git bisect run`. Go on only if the check passes
   before the change and fails with it. If it fails on old commits too, a package
   update or an outage may be the cause, and undoing a change won't help.
3. **Look for an earlier undo** in the open and closed pull requests of the branch
   `claude/factory-undo-P`. Count only those whose branch is in this repo
   (`head.repo.full_name` is this repo), because anyone can use that name in their
   own copy.
   - One is open: go on with whatever step it still lacks. If nothing is missing,
     give its link and stop.
   - The owner closed one without merging it: that was a no. You can't propose it
     again.
   - Only the branch is on GitHub: continue from it.
4. **Undo it.** Create the branch `claude/factory-undo-P` from main and undo everything that
   P added to main.
   - One commit: `git revert --no-edit COMMIT`.
   - A merge commit: `git revert --no-edit -m 1 COMMIT`.
   - Several commits: revert each one, the newest first.
   - A conflict: later work depends on the change. Run `git revert --abort`. You can't
     propose an undo, because the owner has to choose.
5. **Add a test for it.** Give the `builder` the problem and the branch, and ask for
   one test that catches the problem and nothing else. Skip this if a test in the
   project already caught it. Run the new test on main yourself. It must fail there
   and pass on the branch.
6. **Check, push and review** as in steps 5 to 7 of `/run-task`. The branch for
   `factory unchanged` is `claude/factory-undo-P`, here and before step 8. Tell the
   `reviewer` that the task is to undo P and add the test, and that the removed code is
   meant to go. If `factory changes` fails, P changed protected files. Only the owner may
   undo those, so you can't propose it.

   If the builder is stuck, two rounds of review end without approval, or the work changed
   during a review, you can't propose the undo either. Don't use the way to stop from
   `/run-task`.
7. **Offer the way back.** Open an issue called `Try again: TITLE OF P`, unless there
   is one. Give it the Goal, Done means and Do not touch of the original task, and
   add the problem to "Done means". Don't add the `ready` label: the owner decides
   whether to try again.
8. **Open the pull request** with the title `Undo "TITLE OF P"` and the text below.
   The queue starts nothing new until the owner merges or closes it.

## When you can't propose an undo

This is the only way to end without an open undo pull request, unless the tests
pass after all. Tell the owner what is broken, what you tried and what you suggest:

- **Without a run name:** reply to the owner.
- **With a run name,** also for `/run-queue now`: open an issue called
  `Main is broken` with that text and the label `pause`, unless one is open. It
  stops the queue until the owner closes it. Without it, the queue would meet the
  same problem again and again.

## Pull request text

    Undoes #P

    ## What broke
    <what a person saw, and how you confirmed that this change caused it>
    ## What you lose
    <what P added, which is gone until it is built again>
    ## How it was checked
    <the new test, on main and on this branch>
    ## Trying again
    <link to the issue from step 7, and what to do if the owner wants it>
