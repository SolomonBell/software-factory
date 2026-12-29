---
name: package-updater
use: The task moves a project to newer versions of packages, a language or tools that it uses, also when the old one has a known security hole, or takes out one that it doesn't need. Not for adding a new package for a feature.
---

## Build

- Check both a clean install and an upgrade over the supported previous version in isolated
  environments.
- Run all tests before the first change, and note which ones fail already. Go on if the update
  should repair them, or if they have nothing to do with it.
- Find out why each version is as it is. A fixed old version often has a reason in the history or
  in a note next to it.
- Read the list of changes of every version between the old and the new one. Look for "breaking",
  "removed" and "deprecated", and search the project for each name.
- Go one package at a time, and run the tests after each. A big step, such as from 2 to 5, goes by
  way of 3 and 4 if the guide says so.
- Take the newest version that is finished, not a test version. Check that it is still looked
  after, that it supports the project's language version, and that its license still fits.
- Let the package tool write the lock file. Never change it by hand, and look at what else moved.
- Check the exact name of each package. Names that look almost right can be traps. New packages
  that come along with an update need the same look.
- Warnings about things that will go away soon belong to the task if the update brought them.
- Tests prove little about a package that they never use. Try what it does by hand.
- To take a package out, search for its import, its command and its settings first.
- Make all changes that the update needs, in the code and in packages that must move with it, and
  name those. Leave all others alone.
- The version of a language or tool often stands in several places: settings, a version file, a
  container file, the checks on GitHub, the guide. Search for the old number everywhere. Name the
  places that you may not change.

Stop and say so, instead of guessing, when:

- the tests that fail already make it impossible to judge the update
- no version that does what the task wants fits: each needs changes far beyond the plan, has
  another license, costs money, or drops a system that the project promises. If a smaller step
  fits, take that one and name the larger one in the report
- a file that you may not change has to change too, and the project doesn't work without that

Say in the report each package with its old and new version, why it was updated, what in its list
of changes concerns this project, what came along, and what you tried by hand.

## Review

- Run the same small consumer from outside each checkout. Compare imports, configuration
  defaults and installed commands.
- Install from nothing in a new environment, and run all tests. Your old environment can hide a
  missing package.
- Compare the lock file before and after. Name each package that is new, gone or older than before.
- Search for the old version number yourself.
- Check three points in the lists of changes against the code yourself.
- Use the parts of the project that need the updated packages, without the tests.
- Read the output of the tests and the build for new warnings.
- Check that no version was opened so wide that the next install can bring in anything.
