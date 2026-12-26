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
replaced them. In that run the finished code was also on the same computer as the agents,
who were only told not to look at it. None of them said that it did.

The second run, on the same day, solved 5 of the 6 harder tasks. The two scores can't be
compared.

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

The full benchmark is a poor test for a change to the instructions. The reviewer finds
most mistakes and has them fixed, so the factory solved 5 of the 6 tasks, which leaves
hardly any room to do better. It is also slow, because each task needs several agents.

So `/improve-factory` tests something smaller: the builder's first try, before anyone
reviews it. The builder always gets the same plan, from `benchmark/TASK/plan.txt`, and
Haiku, the smallest Claude model, does the work. The factory doesn't use Haiku for real
tasks yet. If its first try gets good enough, it could build some of them, which would
save usage. A task is solved by the same rules as above.

1. The builder does all six tasks once with the old instructions. If it misses at most
   one, the test stops, because a change could then hardly turn out clearly better.
2. The factory looks for a mistake that happened in at least two tasks, and adds
   something to the builder's instructions.
3. The builder does the tasks again with the new instructions. The round ends early when
   it can't beat the old ones any more. If it solved more, both versions do a second round.
4. If the gain is big enough, Sonnet does the tasks once with the new instructions,
   because it builds the factory's small tasks. If it solves fewer than 4 of the 6, the
   change isn't suggested. One round can only show big harm, not small harm.

After step 3, this command decides if the gain is big enough:

    factory benchmark compare OLD NEW

It says "clearly better" only if luck alone would give such a gain at most 10% of the
time, by [Fisher's exact test](https://en.wikipedia.org/wiki/Fisher%27s_exact_test), and
the held-back tasks did not get worse. With 12 results for each version, 6 solved
against 9 isn't enough, and 6 against 10 is. So only a big gain counts. It also refuses a
change that touches anything but the builder's instructions, or that does more than add to
them. The owner decides on every change that passes.

A better first try doesn't prove that the whole factory gets better. The other agents'
instructions can't be tested this way. The results are in `benchmark/first-builds.jsonl`
and don't count as benchmark scores. `factory dashboard` shows them in a section of
their own.

**First test, December 25, 2026.** Sonnet did the work, because Haiku wasn't used for this
yet. It solved 5 of the 6 tasks at its first try, so the test stopped after step 1 and
changed nothing. It was one round, so one task more or less could be luck. After that,
the test was changed to use Haiku, which was expected to make more mistakes. This leaves
more room for a gain, but a gain on Haiku doesn't prove one on the bigger models.

**Second test, December 25, 2026.** Haiku solved 4 of the 6 tasks with the old instructions.
The factory then wrote itself one new rule: check every case that the words of a task
cover, also rare ones. With it, Haiku solved 3 of 6. So the rule wasn't added. It did
solve the task that it came from, but missed two that had worked before. This was one round
for each version, so a difference of one task can be luck, and it doesn't prove that the
rule does harm.

So the test has run as far as writing a rule, testing it and rejecting it. A second round,
the check with Sonnet and suggesting a change have never been needed. No change has raised
the score yet, and that is why phase 7 isn't done.

## Adding a task

Add it to `benchmark/tasks.toml`, with the issue's text in `benchmark/TASK/task.md` and
its checks in `benchmark/TASK/check.py`. The planner writes `benchmark/TASK/plan.txt`
from the starting point, without seeing the checks. Keep the tasks in the order in which
they were first done. The checks may only ask for what the task's "Done means" says. After
a change to the tasks, old scores can't be compared with new ones, so do it rarely.
