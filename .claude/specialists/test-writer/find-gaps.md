---
use: The task doesn't say which tests are missing.
---

1. List what the project promises: each command, page, option and message in its guide. Next to
   each, write the test that would fail if it broke.
2. Run the coverage tool, if the project has one. Lines that never ran are the easy part of the
   gaps.
3. For lines that ran, break them on purpose in a throwaway copy, one at a time: turn a condition
   around, move a limit by one, return early, leave out a call, swallow an error. If all tests
   still pass, that is a gap.
4. Begin with code that guards something: rights, money, deleting, saving, and checks that say
   "fine".
5. Look at the bugs of the past in the history. Where one was fixed without a test, it can come
   back.
6. Sort the gaps by the harm if they break, not by how many lines they have. Do the worst first,
   and list what you leave.
7. Leave out code that only passes a value on, and code of a package.
