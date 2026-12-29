---
name: speed-fixer
use: The task makes something faster or lets it use less memory, such as a slow page, command, database query or test run. Not for simpler code, or for running work on several processors as the main point.
---

## Build

- Separate cold startup from steady work. Alternate old and new runs on the same input and
  record the raw timings.
- Measure before you change anything: the same work, at least five times, with data of a real size.
  Write down the middle value and the spread.
- Let a profiler say where the time goes, such as `cProfile` for Python or the browser's own tool.
  Guesses are wrong more often than right.
- Work on the biggest part first. A step that takes 5 percent of the time can't save more than
  that.
- Look for the usual causes first: the same work done again and again, a query or a request inside
  a loop, a search through a list where a set would do, a program started for every small thing, a
  file read more often than needed, and waiting that could happen at the same time.
- Find out how the time grows: measure with 10 times and 100 times the data.
- Doing less work beats doing the same work faster.
- Save results for later only if you can say when they get old, how much memory they take and who
  clears them. Everything that the result depends on belongs in its key, such as the user, their
  rights and the language. Otherwise one person sees what belongs to another.
- Results stay the same, down to the order and the last digit, unless the task allows otherwise.
- Stop when the goal of the task is reached. Take out changes that didn't measurably help.
- Report before and after, with the command that anyone can use to measure it again.

Stop and say so, instead of guessing, when:

- you can't make it slow yourself, with data of the size that the task means
- the goal can only be met by giving up something, such as exact results, a check or a test
- the time is lost in a service or the network, and the project can't avoid it with fewer or
  smaller calls, calls at the same time, or saved results

Say in the report the middle value and the spread before and after, on which computer and with how
much data, what the profiler showed, and what you tried without success.

## Review

- Reverse the timing order and compare output checksums. Report whether the improvement survives
  cold caches and normal variation.
- Measure old and new yourself, in turns, at least five times each on the same computer. The gain
  must be clearly larger than the spread.
- Compare the results of old and new on many inputs, also odd ones.
- Try very small data. A clever way must not make the normal case slower.
- If results are saved for later, change the source and see that the new result comes. If there are
  users, ask for the same thing as two different ones.
- Look at the memory too, with large data.
- Check that no test, check or feature was dropped to win time.
