# Benchmark

The benchmark answers one question: does a change to the factory's instructions make
it better or worse? It lets the agents redo six tasks that the factory finished
before, then scores each result.

## What a score means

A task is solved when all three are true:

- its hidden checks pass
- the project's own tests pass
- no protected file was changed

The hidden checks only run the `factory` command and look at what it does, so a different solution from
the original can pass. They can't judge how readable the code is. One missed detail is enough to fail a
task.

Six tasks are few, and agents don't work the same way twice. One more or one fewer solved task can be
luck.

## Results

| Date | What was tested | Solved |
| --- | --- | --- |
| December 25, 2026 | The whole factory, on ten easier tasks | 10 of 10 |
| December 25, 2026 | The whole factory, on the six tasks of today | 5 of 6 |
| December 25, 2026 | Sonnet's first try, with the old instructions | 5 of 6 |
| December 25, 2026 | Haiku's first try, with the old instructions | 4 of 6 |
| December 25, 2026 | Haiku's first try, with one new rule | 3 of 6 |

The two scores of the whole factory can't be compared. In the first run, the finished code was also on
the same computer as the agents, who were only told not to look at it. None of them said that it did.
[Improving itself](#improving-itself) explains the other three.

## Keeping it honest

- The checks are in `benchmark/`, which is protected. Agents get a copy of the project
  from before the task, without its history and without the checks for it.
- While the agents work, every copy of the finished code is deleted from their computer.
  They could still get it from GitHub. They are told not to, but that is a request, not
  a lock.
- Two tasks are held back. Only the number of them that were solved is saved, never
  which ones, so a change can't be made to fit them.

## Commands

    factory benchmark list
    factory benchmark prepare TASK FOLDER
    factory benchmark score TASK FOLDER
    factory benchmark score-held-back FOLDER
    factory benchmark verify [TASK ...]

`verify` finds broken tasks: every task must fail on the code from before it was done,
and pass on the real solution. It can't show that a check accepts every good solution
or catches every bad one. It needs the repo's full history, and Node for the web page.

To run the whole benchmark, ask Claude to use `/run-benchmark`. It uses a lot of the
weekly allowance, so run it at most once a week. It never starts by itself. Results
go in `benchmark/results.jsonl`, and `factory dashboard` shows them.

## Improving itself

The full benchmark is a poor test for a change to the instructions. The reviewer finds
most mistakes and has them fixed, which leaves hardly any room to do better.

So `/improve-factory` tests something smaller: the builder's first try, before anyone
reviews it. The builder always gets the same plan, from `benchmark/TASK/plan.txt`, and
Haiku, the smallest Claude model, does the work. The factory doesn't use Haiku for real tasks yet. A
task is solved by the same rules as above.

1. The builder does all six tasks once with the old instructions. If it misses at most
   one, the test stops, because a change could then hardly turn out clearly better.
2. The factory looks for a mistake that happened in at least two tasks, and adds
   something to the builder's instructions.
3. The builder does the tasks again with the new instructions. The round ends early when it can't beat
   the old ones any more. If it solved more, both versions do a second round.
4. If the gain is big enough, Sonnet does the tasks once with the new instructions, because it builds the
   factory's small tasks. If it solves fewer than 4 of the 6, the change isn't suggested.

After step 3, this command decides if the gain is big enough:

    factory benchmark compare OLD NEW

It says "clearly better" only if luck alone would give such a gain at most 10% of the
time, by [Fisher's exact test](https://en.wikipedia.org/wiki/Fisher%27s_exact_test), and
the held-back tasks did not get worse. With 12 results for each version, 6 solved
against 9 isn't enough, and 6 against 10 is. It also refuses a change that touches anything but the
builder's instructions, or that does more than add to them. The owner decides on every change that passes.

A better first try doesn't prove that the whole factory gets better, or that a bigger model does. The
other agents' instructions can't be tested this way. The results are in `benchmark/first-builds.jsonl`
and don't count as benchmark scores.

**What happened so far.** With Sonnet, the test stopped after step 1, so it now uses Haiku. With Haiku,
the factory wrote itself a rule: check every case that the words of a task cover, also rare ones. It
solved the task that it came from, but missed two that had worked before, so it wasn't added. This was one
round for each version, so it can be luck. A second round, the check with Sonnet and suggesting a change
have never been needed, and that is why phase 7 isn't done.

## Adding a task

Add it to `benchmark/tasks.toml`, with the issue's text in `benchmark/TASK/task.md` and
its checks in `benchmark/TASK/check.py`. The planner writes `benchmark/TASK/plan.txt`
from the starting point, without seeing the checks. Keep the tasks in the order in which
they were first done. The checks may only ask for what the task's "Done means" says. After
a change to the tasks, old scores can't be compared with new ones, so do it rarely.

### When hidden checks stop unexpectedly

The outer pytest process has its own 20-minute deadline. A timeout, interrupted
session, missing tests, or disagreement between the exit code and the report
invalidates the trial. Keep the incident in the experiment notes and investigate
before retrying the same inputs. A completed run with a failing assertion still
counts as an unsuccessful solution. Setup and project tests retain their separate
deadlines. On POSIX the factory stops the process group on timeout.
