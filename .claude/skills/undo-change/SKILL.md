---
name: undo-change
description: Proposes undoing a merged change that broke something, with a test that catches the problem. Use when the owner says a merged change broke something, or when run-task finds that the tests fail on main.
---

# Undo a change

A merged change broke something. You propose going back to how it was, so that
main works again. Fixing the change comes later, as a normal task.

The rules of `/run-task` apply here too: its checks, recording progress if you have
a run name, and when to stop. **Never merge the undo yourself, and never push to
main.** If there is no issue to comment on, tell the owner directly.

You need the project's repo and either a description of what is broken or the
failing test. The pull request that caused it helps, but you can find it yourself.

## Steps

1. **Look for an earlier undo.** If an open pull request already undoes this
   change, report its link and stop.
2. **See the problem yourself** on the newest main. If you can't, say what you
   tried and stop. If the tests failed, run them once more in a fresh environment.
   A package update or an outage can break them too, and undoing a change won't
   help with that.
3. **Find the change.** Write a check outside the project that fails now and passed
   before. A failing test can be the check. Run it on the commit just before the suspected
   change and on the change itself. If you have no suspect, use `git bisect`. Go on
   only if the check passes before the change and fails with it.
4. **Undo it.** On a new branch from main called `claude/factory-undo-P`, where P is
   the number of the pull request, run `git revert --no-edit COMMIT`. If git reports a conflict,
   later work depends on the change. Run `git revert --abort` and stop, because the
   owner has to choose.
5. **Add a test for it.** Give the `builder` the problem and the branch, and ask for
   one test that catches the problem and nothing else. Skip this if a test in the
   project already caught it. Run the new test on main yourself. It must fail there
   and pass on the branch.
6. **Check, push and review** as in `/run-task`. Tell the `reviewer` that the task
   is to undo P and add the test, and that the removed code is meant to go.
   If `factory changes` fails because P changed protected files, stop. Only the
   owner may undo those.
7. **Open the pull request** with the title `Undo "TITLE OF P"` and the text below.
8. **Offer the way back.** Open an issue with the Goal, Done means and Do not touch
   of the original task. Add the problem to "Done means". Don't add the `ready` label: the owner
   decides whether to try again. Link the issue in the pull request.

## Pull request text

    Undoes #P

    ## What broke
    <what a person saw, and how you confirmed that this change caused it>
    ## What you lose
    <what P added, which is gone until it is built again>
    ## How it was checked
    <the new test, on main and on this branch>
    ## Trying again
    <link to the new issue, and what to do if the owner wants it>
