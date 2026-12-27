# What exists, in detail

The [README](../README.md#what-exists-today) has the short version of this page.

## Every phase

- **Working** means it has done real work.
- **Built, not tried** means it is finished and tested, but hasn't done its real job yet.
- **Not built** means there is nothing to use yet.

### 1. Foundation

- **Working:** Task form, project settings, automated tests, check for passwords and keys
- **Built, not tried:** [GitHub's lock on `main`](merge-rules.md). It is off, because it's
  only free for public repos

### 2. One task at a time

- **Working:** Planner, builder and reviewer. The reviewer works in a copy, with a check that
  the real work didn't change meanwhile

### 3. Runs by itself

- **Working:** Schedule, task list, run log. On December 26, 2026, Claude's usage limit
  stopped a run in the middle of a step. After the reset, Claude woke the same run, which went
  on by itself and finished that step. The log has a gap of 47 minutes. `factory report` and
  the dashboard page don't count such a wait as working time. On December 27, the limit stopped the
  factory again, on purpose this time, with three tasks under way. After about an hour, the same run
  went on by itself. No finished work was lost, but two reviews had to start again. The limit has not
  yet stopped a task in another project. The wait for the owner's answer
  within a run doesn't count either. Pausing: with a pause issue open, a run stopped at once,
  although three tasks were waiting. On December 27, a run was silent for two hours, because one
  builder measured for longer than that. The next run took over its three tasks, and the slow run
  noticed that and stopped without changing anything. Builders now have the rule to reply within
  an hour
- **Built, not tried:** The normal night hours, a new run that takes over from one that was cut
  off and never came back

### 4. Idea to app

- **Working:** Starter projects, a plan from an idea, step-by-step building, and hidden tests
  by a separate tester. Tried with TestIdea, first as a small app: seven steps, of which the
  reviewer sent two back once, and then all 12 hidden tests passed. The idea was made up by
  Claude for this test, and the owner allowed Claude to approve the plan

### 5. Get it online

- **Working:** Pictures in pull requests. Launch with Vercel: TestIdea has been online since
  December 26, 2026, at [testidea.vercel.app](https://testidea.vercel.app). `factory online`,
  which compares a website with the project's files after a launch. It found the real website
  the same as the project, with nothing private on it. After the next merge, the website
  updated itself
- **Built, not tried:** Undoing a bad change (tried on a copy only)

### 6. Measure

- **Working:** Report, dashboard page with the merge rate, morning summary,
  [benchmark](benchmark.md) that scores the factory. Scores on December 25, 2026: 10 of 10 on
  easy tasks, then 5 of 6 on harder ones. The dashboard page has a chart of these scores and
  one of the builder's first tries. It can show one project, or every project on one page

### 7. Improve itself

- **Working:** A lighter Claude model for small tasks. If it saves usage isn't known yet. To
  find out, runs save which model built each task, and `factory report` compares the models'
  first tries. There are too few tasks with a saved model to compare yet. The
  [self-improvement test](benchmark.md#improving-itself): it can write itself a new rule, test
  it and reject it. The one rule it tried didn't raise the score: 3 of 6 tasks, against 4 of 6
  without it. That was one try each, so luck can play a part
- **Built, not tried:** The end of that test, for a rule that does raise the score: a second
  round, a check with a bigger model and suggesting the rule to you. Lessons for the builder
  from what reviews find. The list is still empty

### 8. Parallel builders

- **Working:** Up to three builders at once, if their plans don't change the same code. Two
  worked at once in two runs, and three in the run after that. All three tasks were approved
  at the first review

### 9. Many projects

- **Working:** One run that takes tasks from every project on [a list](projects.md). There are
  two on it: this repo and TestIdea. Several runs have worked on both since December 26,
  2026. The dashboard can show every project on one page, and one message can sum up all of
  them. Finished tasks take one line for each project in it

### 10. Checking agents

- **Working:** Agents that look for security, docs, test and package problems, and one that
  suggests ideas. Commands they use for broken links, `factory` commands and options that
  don't exist, untested code, and outdated or unsafe packages. Ten suggestions were accepted,
  and the factory built them

### 11. Setup for others

- **Working:** The copy that is installed in TestIdea's repo built a task by itself, from
  issue to a reviewed pull request, on December 26, 2026. It used only the `factory` command
  from this repo
- **Built, not tried:** A command that installs the factory in another project, with the forms
  for tasks, ideas and pauses, updates it, and takes it out again. The update was used once
  for real, in TestIdea's repo. In TestIdea's repo, the agents loaded too late, so general
  agents used their instructions. Nobody but Claude has installed it yet
- **Not built:** A license that lets others use it

### 12. Full-size app

- **Working:** A second written idea grew TestIdea into a planner for a whole semester, with
  lists, repeating tasks, search, a month view and use without internet. It took ten steps, of
  which the reviewer sent three back once. All 12 hidden tests passed the first time. It is
  [online](https://testidea.vercel.app). The owner added a task on a phone, and it was still
  there after closing the page. The rest was only tried in one browser on a computer

### 13. Specialists

- **Working:** Twenty-four specialists, each used in a real task that named it. Only the data cleaner's
  page was [compared with an older one](specialists.md#does-a-longer-page-help). In a real task, the planner has never
  picked a specialist that the task didn't name. It did so once in a made-up project
  - The security hole fixer, on December 26, 2026, in TestIdea's repo. The app's page now lets
    the browser run only its own files. The reviewer loaded about 100 files with harmful or odd
    texts, and nothing ran. It approved the work the first time
  - The data cleaner, in this repo. It cleaned [a table of
    penguins](../examples/penguins/README.md)
  - The chart maker, in this repo. It drew [what sets the three species of penguins
    apart](../examples/penguins/README.md#what-sets-the-species-apart)
  - The table model builder and the model checker, together on one task in this repo. They
    trained a small model that [guesses the sex of a
    penguin](../examples/penguins/README.md#can-a-model-tell-the-sex). It was right for 78 of 85
    penguins that it hadn't seen. Always the same answer was right for 43
  - The test writer, in this repo. It added 50 test cases for parts of the factory that no test
    checked, such as whether GitHub hears about a password that was found
  - The code simplifier, in this repo. It split the code of the dashboard into two clear files
  - The phone layout fixer, in TestIdea's repo. Every screen now fits on a small phone, also
    sideways and with the browser's text at 200 percent. This was measured in one browser on a
    computer, not on a real phone
  - The accessibility fixer, in TestIdea's repo. The page can be used with the keyboard alone, and
    its forms have names that a screen reader can say. The reviewer sent it back twice, because
    holding a key or pressing it twice could lose something, such as typed text. That was fixed,
    and then approved. It was tried in one browser on a computer, without a real screen reader,
    so it doesn't prove that everyone can use the page
  - The speed fixer, in this repo. It made the factory's own tests faster: all of them, about
    2550, now take 61 seconds and not 80. That is 24 percent less, and the goal was 25. Each
    number is the middle one of three runs on the same computer, with the tests dealt out to 4
    processes on 4 cores. Most of the time went into starting small programs, often to make the
    same starting folder again. Now it is made once in each process and then copied. The reviewer
    sent it back once, because many tests only passed for an administrator
  - The README writer, in this repo. It shortened two guides by more than a third: the one about
    [projects](projects.md) from 1289 to 803 words, and the one about
    [experiments](experiments.md) from 2354 to 1514. It also corrected claims in them that were
    no longer true. No beginner has tried the new guides yet
  - The database designer and the SQL writer, in this repo. They planned [the database of a small
    made-up library](../examples/library/README.md), moved it to a better structure without losing
    anything, and answered three questions with it
  - The algorithm solver, in this repo. It planned [a small made-up
    conference](../examples/timetable/README.md) in 6 time slots and proved that 5 aren't enough
  - The simulation builder, in this repo. It imitated [the waiting line of a made-up
    cafe](../examples/waiting-line/README.md) and says how sure its answer is. The reviewer sent
    it back once, because two columns of the output ran together for a very quiet cafe
  - The neural network builder and the image model builder, in this repo. They trained [a small
    network that reads handwritten digits](../examples/digit-network/README.md). It got about 342 of
    360 pictures right, and a simple model 345, so it isn't better
  - The report writer, in this repo. It summed up [what the penguins
    showed](../examples/penguins/report.md) on one page. The reviewer sent it back once with three
    corrections, such as a sentence that said more than the programs show
  - The network builder and the parallel code builder, in this repo. They made [a tiny
    chat](../examples/chat/README.md). In a test, 100 people at once each got every message of the
    others exactly once and in the right order
  - The API builder and the page builder, in this repo. They put [the small library on a web
    page](../examples/library-page/README.md). It was tried in one browser on a computer, and not
    on a real phone or with a screen reader
  - The feature maker and the model tuner, in this repo. They tried to improve [a small wine
    model](../examples/wine-columns/README.md) with new columns and better settings. Nothing
    helped more than luck
  - The data collector stopped once, and rightly so: the task named an address that the site's
    owner closes to programs. So it doesn't count as used yet
- **Built, not tried:** The other specialists of [the 32 that are
  written](specialists.md#the-list). A specialist is [know-how for one narrow kind of
  work](specialists.md). The planner picks up to two for a task, the builder follows them, and
  the reviewer uses their checks. A project can [change
  them](your-specialists.md) or add its own. An agent that knew only the guide did that in a
  made-up shop's project. A builder and a reviewer then cleaned the shop's order table and
  followed its owner's rule, skill and check. No real project has used this yet. For machine learning, there are also [tools that search for
  the best model](experiments.md): they try many settings, record every result and compare the
  best ones, close ones also repeat by repeat, and the first one with a simple guess that you
  can mark. You pick the winner. They were tried twice on real public data, with [handwritten
  digits](../examples/digits/README.md) and [the alcohol of a
  wine](../examples/wine/README.md), but not on a graphics card. The mark for the simple guess
  came later and was only tried in tests
- **Not built:** Machine learning on a real project

## What comes next

1. Phase 13: real tasks for the other specialists.
2. Clean up the code and the guides until everything is thorough and clean. Then the owner makes
   this repo public.

Phase 7 is done when a change that the factory suggested raises its score. Another test
makes sense once reviews have shown more mistakes to learn from.

Phase 11 waits for a license.

## The numbers so far

From the run log, for this repo only, on December 26, 2026:

- **52 tasks** got a finished pull request, in three days and ten runs. All 52 were merged.
- **39 of the 52** were approved at the first review. The reviewer sent the others back at
  least once.
- **19 minutes** is the average working time for a task. The quickest took 3 minutes and the
  longest 73.
- **One** came back to the owner, because the reviewer had sent it back a third time. The
  factory finished it after the owner allowed one more round.

The tasks were small and clearly described, and Claude wrote most of the descriptions too.
So these numbers say little about vague or big tasks.

`factory dashboard` makes a web page of such numbers from the run log. Its "Back to the
owner" counts only the tasks that still wait there:

<img src="images/dashboard.png" width="640" alt="The dashboard page: 52 tasks with a pull request, 75 percent approved at the first review, finished tasks per day and time per step">

## The two apps from an idea

The factory built an [idea](ideas.md) twice, both times with TestIdea:

| | First version | Full-size version |
| --- | --- | --- |
| What it is | A list of tasks by day | A planner for a whole semester, with lists, repeating tasks, search and a month view |
| Steps | 7 | 10 |
| Steps that the reviewer sent back | 2, once each | 3, once each |
| Automatic tests at the end | 84 | 261 |
| Hidden stories that passed the first time | 12 of 12 | 12 of 12 |
| Time to build, after the plan was approved | About 50 minutes | About two and a half hours, with a wait of 47 minutes for Claude's usage limit |

In this test, Claude also did the owner's part, with the owner's permission. It made up
both ideas, approved both plans, tried both versions in a browser and merged them. So it
isn't proven yet how well this works with someone's own idea. TestIdea is made up, so nobody
should rely on it. Its code is in another repo, which is private.

## One real task, step by step

This is [task 117](https://github.com/SolomonBell/software-factory/issues/117), from
December 26, 2026, with the times in Pacific time. The factory built it at the same time as
two others.

1. **The task.** `factory doctor`, a command that checks a project's setup, should notice
   when somebody forgot to put the factory's files on GitHub. The issue lists what "done"
   means in six points, and which files are off limits.
2. **9:02 AM, the plan.** The planner read the code and wrote a short plan on the issue. It
   called the task small, so a lighter Claude model got to build it.
3. **9:07 AM, the build.** The builder wrote the code, its tests and the guide's new part.
4. **9:12 AM, the checks.** The run started all tests itself, and looked for passwords and
   for changes to protected files.
5. **9:15 AM, the review.** The reviewer got the task and a copy of the work, but not the
   builder's explanation. It tried the command in throwaway projects and approved.
6. **9:21 AM, the pull request.** [Pull request 122](https://github.com/SolomonBell/software-factory/pull/122)
   explains in plain words what changed, how each point was checked and one small gap that
   no test guards.
7. **The yes.** It was merged after GitHub had repeated the tests.

Not every task goes this smoothly. For [task 140](https://github.com/SolomonBell/software-factory/issues/140),
the reviewer found private files that the new check never looked at, and sent the work back.
The builder fixed that, and the second review approved it.
