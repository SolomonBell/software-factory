---
use: The problem comes and goes, such as a test that fails now and then.
---

1. Repeat it until you know how often it fails: 50 or 100 times, with the seed, the order and the
   time written down for each run. Stop earlier if one run is long.
2. Compare a run that failed with one that didn't: order of the tests, seed, time of day, computer,
   number of processors, how busy it was.
3. Make it more likely, one guess at a time: run the test alone and after each other one, in random
   order, many at the same time, on a busy computer, with another time zone, with a slow or missing
   network, with a clock at midnight or at the end of a month.
4. If a change makes it fail every time, you have the cause or are close to it. Turn that into the
   test.
5. Two things at once: put a short pause between reading and writing on purpose, in a throwaway
   copy. If it then always fails, that is the gap.
6. What stays from one run to the next: files, a database, ports, saved results, settings of the
   environment, a variable for the whole program.
7. Never "fix" it with a second try or a longer pause.
8. Afterwards, repeat it often enough: if it failed in 1 of 20 runs, about 60 good runs in a row
   show with 95 percent that it is better, and 100 are safer.
