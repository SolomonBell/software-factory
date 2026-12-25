# Benchmark

The benchmark answers one question: does a change to the factory's instructions make
it better or worse? It lets the agents redo six tasks that the factory finished
before, then scores each result.

## What a score means

A task is solved when all three are true:

- its hidden checks pass
- the project's own tests pass
- no protected file was changed

The hidden checks only run the `factory` command and look at what it does, so a
different solution from the original can pass. They can't judge how readable the code
is. The reviewer does that.

One missed detail is enough to fail a task. The tasks have long lists of what must be
true, and nearly every point on them has checks.

Six tasks are few, and agents don't work the same way twice. One more or one fewer
solved task can be luck.

The first run, on December 25, 2026, solved 10 of 10, but with other and much easier
tasks. A test that everyone passes can't show if something gets better, so harder tasks
replaced them. The two scores can't be compared. In that run the finished code was also
on the same computer as the agents, who were only told not to look at it. None of them
said that it did.

## Keeping it honest

- The checks are in `benchmark/`, which is protected. Agents get a copy of the project
  from before the task, without its history and without the checks for it.
- While the agents work, every copy of the finished code is deleted from their computer.
  They could still get it from GitHub. They are told not to, but that is a request, not
  a lock.
- Two tasks are held back. Only the number of them that were solved is saved, never
  which ones, so a change can't be made to fit them. If only the other four improve, the
  factory has learned the test and has not become better.

## Commands

    factory benchmark list
    factory benchmark prepare TASK FOLDER
    factory benchmark score TASK FOLDER
    factory benchmark score-held-back FOLDER
    factory benchmark verify [TASK ...]

`verify` finds broken tasks: every task must fail on the code from before it was done,
and pass on the real solution. It can't show that a check accepts every good solution
or catches every bad one, so changes to the checks still need a careful review. It
needs the repo's full history, and Node for the web page.

To run the whole benchmark, ask Claude to use `/run-benchmark`. It uses a lot of the
weekly allowance, so run it at most once a week. It never starts by itself. Results
go in `benchmark/results.jsonl`.
`factory dashboard` shows the score of each finished run from that file.

## Improving itself

With `/improve-factory`, the factory looks for a pattern in its failed tasks, changes
one agent's instructions, and does the benchmark twice with the old and twice with the
new version. A benchmark run from the last seven days counts as the first one with the
old version. If the old version misses at most one of the 6 tasks there, the factory
stops, because a change could then hardly turn out clearly better. Then this command
decides:

    factory benchmark compare OLD NEW

It says "clearly better" only if luck alone would give such a gain at most 10% of the
time, by [Fisher's exact test](https://en.wikipedia.org/wiki/Fisher%27s_exact_test), and
the held-back tasks did not get worse. With 12 results for each version, 6 solved
against 9 isn't enough, and 6 against 10 is. So only a big gain counts. It also refuses a
change that touches anything but one agent's instructions, or that does more than add to
them. The owner decides on every change that passes.

This hasn't been done yet. It needs more finished tasks to learn from, and it uses a lot
of the weekly allowance.

## Adding a task

Add it to `benchmark/tasks.toml`, with the issue's text in `benchmark/TASK/task.md` and
its checks in `benchmark/TASK/check.py`. Keep the tasks in the order in which they were
first done. The checks may only ask for what the task's "Done means" says. After a change
to the tasks, old scores can't be compared with new ones, so do it rarely.
