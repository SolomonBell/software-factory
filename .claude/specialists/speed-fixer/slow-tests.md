---
use: The tests take too long.
---

1. Let the test tool list the slowest tests, such as `pytest --durations=25`. It shows the
   preparation of a test (`setup`) apart from the test itself (`call`). Often the preparation is
   the slow part.
2. Look for: a fixed pause, the real internet, starting a program for each small check, building
   the same large thing for each test, and one test that does the same as another.
3. Prepare something once for many tests only if no test changes it. Otherwise one test depends on
   another. Give each a cheap copy.
4. Run tests side by side only if they share no files, ports or database. Try it at least three
   times, and with another number of workers.
5. Never win time by checking less: don't skip a test, make its data trivial, or loosen a check. If
   a test has no use, say so and let the owner decide, unless the task allows it.
6. Break the code on purpose in a few places, with the old and with the new tests. The same breaks
   must be noticed.
7. Compare the number of tests before and after, and explain each difference.
8. Report the time on the same computer, and with the same number of workers.
