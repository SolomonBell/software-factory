---
name: package-updater
use: The task moves a project to newer versions of packages, a language or tools that it uses, or takes out one that it doesn't need. Not for adding a new package for a feature.
---

## Build

- Run all tests before the first change. If they fail already, stop and say so.
- Find out why each version is as it is. A fixed old version often has a reason in the history or
  in a note next to it.
- Read the list of changes of every version between the old and the new one. Look for "breaking",
  "removed" and "deprecated", and search the project for each name.
- Go one package at a time, and run the tests after each. A big step, such as from 2 to 5, goes by
  way of 3 and 4 if the guide says so.
- Take the newest version that is finished, not a test version. Check that it is still looked after,
  that it supports the project's language version, and that its license still fits.
- Let the package tool write the lock file. Never change it by hand, and look at what else moved.
- Check the exact name of each package. Names that look almost right can be traps. New packages that
  come along with an update need the same look.
- Warnings about things that will go away soon belong to the task if the update brought them.
- Tests prove little about a package that they never use. Try what it does by hand.
- To take a package out, search for its import, its command and its settings first.
- If an update needs more than small changes, leave that package as it is and say what it would take.

## Review

- Install from nothing in a new environment, and run all tests. Your old environment can hide a
  missing package.
- Compare the lock file before and after. Name each package that is new, gone or older than before.
- Check three points in the lists of changes against the code yourself.
- Use the parts of the project that need the updated packages, without the tests.
- Read the output of the tests and the build for new warnings.
- Check that no version was opened so wide that the next install can bring in anything.
