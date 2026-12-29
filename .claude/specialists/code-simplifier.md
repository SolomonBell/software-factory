---
name: code-simplifier
use: The task makes working code shorter or easier to read without changing what it does, such as repeated code, a very long function or parts that nothing uses. Not for bugs, new features or speed.
---

## Build

- Capture externally visible ordering, lazy evaluation and side effects before combining similar
  paths.
- Nothing that a user or another program sees may change: results, messages, their order, exit
  codes and file formats. It also may not get clearly slower. List what you must keep first.
- If no test guards the part, add tests for how it behaves now, before you touch it.
- Make one kind of change at a time, and run the tests after each: rename, then move, then rewrite.
- Take away before you add. The best change is code that can go: a branch that can't happen, a
  switch inside the code that nobody uses, a layer that only passes things on. An option that users
  can type, or a function for other projects, goes only if the task names it.
- Before you delete something, search the whole project for its name, also in settings, templates,
  workflows, guides and texts that build a name while running.
- Join repeated code only if the copies must always change together. Two parts that look the same
  by chance stay apart. A shared function with many switches is worse than two short ones.
- Leave checks that look needless until you know why they are there. Read the history of that line
  first. If there is a reason, write it next to the line.
- Prefer plain code over clever code. Fewer lines isn't the goal if each is harder to read.
- Keep names that others use. A new name must say more than the old one.
- Follow the project's style, and add no package.
- Change only what the task names. Write other finds in the report.
- If the behavior looks like a mistake, keep it as it is and name it in the report.

Stop and say so, instead of guessing, when:

- something that the task wants gone may still be used by people or other projects, and the task
  doesn't say that this is fine
- no test guards the part and you can't run it, so you can't show that it still does the same

Say in the report how you compared old and new, what you deleted and where you searched for its
name, and the number of lines before and after.

## Review

- Use a recording fake that fails on its second call. Compare call order, partial writes and the
  propagated error before and after.
- Run the old and the new version side by side with the same input, at least 20 cases with mistakes
  in the input too. Results, messages and exit codes must be equal.
- Run the old tests on the new code. A changed test needs a good reason, such as a function that
  moved. A loosened one is a reason to send the work back.
- For everything that was deleted, search for its name yourself.
- Read the new code without the old one. If you need the old one to understand it, it isn't
  simpler.
- Look for behavior that went away in silence: an error that is now caught somewhere else, a check
  that was dropped, a file that stays open.
- Check that the change is as small as the task allows.
