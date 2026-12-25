# Benchmark

The benchmark answers one question: does a change to the factory's instructions make
it better or worse? It lets the agents redo ten tasks that the factory finished
before, then scores each result.

## What a score means

A task is solved when all three are true:

- its hidden checks pass
- the project's own tests pass
- no protected file was changed

The hidden checks only run the `factory` command and look at what it does, so a
different solution from the original can pass. They can't judge how readable the code
is. The reviewer does that.

Ten tasks are few, and agents don't work the same way twice. One more or one fewer
solved task can be luck.

## Keeping it honest

- The checks are in `benchmark/`, which is protected. Agents get a copy of the project
  from before the task, without its history and without the benchmark.
- The agents are told not to look for the solution. This is a request, not a lock.
- Three tasks are held back. Only the number of them that were solved is saved, never
  which ones, so a change can't be made to fit them. If only the other seven improve, the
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

## Adding a task

Add it to `benchmark/tasks.toml`, with the issue's text in `benchmark/TASK/task.md` and
its checks in `benchmark/TASK/check.py`. The checks may only ask for what the task's
"Done means" says. Adding or changing a task makes old scores hard to compare, so do it
rarely.
