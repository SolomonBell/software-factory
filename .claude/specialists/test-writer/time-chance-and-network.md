---
use: The code depends on the time, on random numbers, on the internet or on several things at once.
---

1. Time: let the code get "now" from outside, or replace the clock in the test with the project's
   own way. Never use the real date. Try the last day of a month, February 29, midnight, and the
   days on which clocks change.
2. Time zone: set one in the test, and try one that is ahead of and one that is behind UTC.
3. Chance: give a fixed seed, or check what must hold for every seed, such as "all numbers come out
   once".
4. Internet: start a small server of your own on this computer, or use saved answers. Try a slow
   answer, half of one, an error page with the answer 200, and no connection.
5. Something that takes a while: wait until it has happened, with a time limit, and never for a
   fixed time.
6. Two things at once: make the bad order happen on purpose, for example by letting one wait at the
   worst place. Repeating a test a thousand times and hoping is no proof.
7. Files: a new folder for each test. Try a name with a space and an accent, a file that is
   missing, and one that can't be read.
8. Run the new tests in another order, alone and with the internet switched off.
