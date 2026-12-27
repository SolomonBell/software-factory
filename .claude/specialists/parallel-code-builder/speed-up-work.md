---
use: One large job should be done faster by sharing it.
---

1. Measure the simple version, and which part of it can be shared. If a quarter can't, it never
   gets more than four times as fast.
2. Choose by what it waits for: network or disk, threads or async; calculating in Python,
   processes; calculating in a library that works outside Python, such as NumPy, often threads, but
   measure.
3. Cut the job into pieces that take about 0.1 to 1 second each. Tiny ones cost more to send than
   to do, and a few large ones leave workers without work at the end.
4. Use the language's own pool, such as `concurrent.futures`, and don't start workers by hand.
5. Send little: a file name and a range, and not the data itself. Give back results, and don't let
   two workers write to one file.
6. Begin with as many workers as there are processors, for waiting work with 10 to 50, and measure
   a few numbers. Look if a library starts threads of its own, because then too many run at once.
7. An error or a stop: get each result, so that the error shows. Stop the rest, clean up, and say
   which pieces are done.
8. Put the results into their order at the end. Adding decimal numbers in another order changes the
   last digits.
9. Report the time for 1, 2, 4 and all workers, with the start included, next to the simple
   version.
