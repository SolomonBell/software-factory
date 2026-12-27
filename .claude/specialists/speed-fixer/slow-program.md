---
use: A command, a function or a script is slow, or needs too much memory.
---

1. Measure the whole first, and find out how much of it is computing and how much is waiting. On
   Linux and a Mac, `time` shows both: if `real` is much more than `user` and `sys` together, the
   program waits.
2. Computing: run the profiler on real data, sort by the time of each function with all that it
   calls, and follow the largest one down until you reach your own code. A profiler makes small
   functions look slower than they are, so measure again without it.
3. Waiting: count the requests, queries, files and started programs. Many small ones are slower
   than one large one.
4. Look for a loop in a loop over the same data, `in` on a long list, a text or list that is copied
   each time it grows, a pattern or file that is prepared again in each round, and sorting inside a
   loop.
5. Look at the start: loading a large package that is rarely needed can take longer than the work.
   In Python, `-X importtime` shows it.
6. Memory: read large files in pieces, and don't keep what is no longer needed. Measure the peak.
7. Try each idea alone and measure. Take it out again if the gain is smaller than the spread.
8. Compare all results with the old version, including their order and the text of error messages.
