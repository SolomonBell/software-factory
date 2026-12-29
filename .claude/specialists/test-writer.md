---
name: test-writer
use: The task's main point is tests for code that already works, such as closing a gap that a coverage report shows. Not for a bug, or for the tests that come with a new feature.
---

## Build

- Check that a failed setup cannot leave files, environment changes or mocks behind for the next
  test.
- Read what the code promises: its guide, its name, its callers. Test that promise, and not how the
  code does it. A test that breaks at every tidy-up does harm.
- Start with what would hurt most if it broke, not with what is easiest to reach. A line that ran
  isn't a line that was checked.
- See each new test fail once: break the code on purpose, run the test, and put the code back. A
  test that never failed proves nothing.
- Try the edges: nothing, one, many, the limit itself and one beyond it, wrong types, odd letters,
  the same thing twice, and a failure halfway.
- Compare with a result that you worked out by hand or from the guide. Never copy the program's own
  output into the test without checking it.
- If the code does something wrong, don't write a test that calls it right. Say so in the report.
  Fix it only if the task allows that.
- Tests must not depend on their order, today's date, the time zone, the internet, a sleep or files
  on one computer. Give them fixed times, and a new folder each.
- Replace only what is slow, costs money or lies outside the project. The more you fake, the less
  the test says.
- Name each test after the behavior, so that a failure explains itself. Use the helpers and the
  style that the project's tests have already.
- Don't change the code only for the tests, unless there is no other way.

Stop and say so, instead of guessing, when:

- the guide and the code disagree about the main thing that the task wants tested, and the task
  doesn't say which one is right. If it is only such a detail, leave that test out, report it and
  finish the rest
- the code can only be tested with a real account, real money or real people's data

Say in the report which behavior is now protected, how you broke the code for each new test, what
the code does wrong, and which gaps are left.

## Review

- Force a fixture to stop halfway in a disposable copy. Run an unrelated test in the same
  process and verify its original environment.
- In a throwaway copy, break the code in five sensible ways, one after the other, such as `<` for
  `<=`, a missing check or a swapped value. Each time, at least one of the new tests must fail.
  Then put the code back. Name the breaks that nothing noticed.
- Look for tests that can't fail: no check at all, a check inside a loop that never runs, a caught
  error, or a comparison of a value with itself.
- Run the new tests alone, in another order and three times.
- Check the expected values against the guide, and not against the code.
- Check that no old test was deleted, loosened or skipped.
- Compare the time that all tests take before and after.
