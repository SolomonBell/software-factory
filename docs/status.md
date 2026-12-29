# What exists, in detail

The [README](../README.md#what-works-today) has the short version of this page.

## Every phase

- **Working** means it has done real work.
- **Built, not tried** means it is finished and tested, but hasn't done its real job yet.
- **Not built** means there is nothing to use yet.

TestIdea is an app that only tests the factory. Its repo is private, so you can't check what is said
about the work in it. You can open [the app](https://testidea.vercel.app).

### 1. Foundation

- **Working:** The form for tasks, project settings, automated tests, and a check for passwords and
  keys.
- **Built, not tried:** [GitHub's lock on `main`](merge-rules.md). It is off, because it's only free
  for public repos.

### 2. One task at a time

- **Working:** The planner, the builder and the reviewer. [One real task](#one-real-task-step-by-step)
  shows them at work.

### 3. Runs by itself

- **Working:** The schedule, the task list, the [run log](https://github.com/SolomonBell/software-factory/blob/claude/factory-log/log.jsonl)
  and pausing. Claude's usage limit stopped a run on December 26 and again on December 27, 2026. Both
  times, the same run went on by itself after the reset. On December 27, a run took over the tasks of
  [a run that was only slow](decisions.md#a-slow-builder-was-taken-for-a-dead-run).
- **Built, not tried:** The normal night hours, and taking over from a run that was really cut off.
  The limit hasn't stopped a task in another project yet.

### 4. Idea to app

- **Working:** Starter projects, a plan from an idea, step-by-step building, and hidden tests by a
  separate tester. [TestIdea](#the-two-apps-from-an-idea) was built this way twice.

### 5. Get it online

- **Working:** Pictures in pull requests, and the launch of a web app with Vercel. TestIdea has been
  online since December 26, 2026, and updates itself after each merge. `factory online` compared the
  website with the project's files and found no difference.
- **Built, not tried:** Undoing a bad change. It was tried on a copy only.

### 6. Measure

- **Working:** The report, the morning summary, the [benchmark](benchmark.md), and a dashboard page for
  one project or for every project on one page. On December 25, 2026, the factory solved 10 of 10 easy
  tasks of the benchmark, and then 5 of 6 harder ones.

### 7. Improve itself

- **Working:** The [self-improvement test](benchmark.md#improving-itself), as far as rejecting a rule.
  The one rule that the factory wrote for itself didn't raise the score. A lighter Claude model also
  builds small tasks, but it isn't known yet if that saves usage.
- **Built, not tried:** The end of that test, for a rule that does raise the score. Lessons for the
  builder from what reviews find: the list is still empty.

### 8. Parallel builders

- **Working:** Up to three builders at once, if their plans don't change the same code. The first three
  were tasks [116](https://github.com/SolomonBell/software-factory/pull/121),
  [117](https://github.com/SolomonBell/software-factory/pull/122) and
  [118](https://github.com/SolomonBell/software-factory/pull/123).

### 9. Many projects

- **Working:** One run that takes tasks from every project on [a list](projects.md). Several runs have
  worked on this repo and TestIdea since December 26, 2026. The dashboard and the summary can show
  every project on one page.

### 10. Checking agents

- **Working:** Agents that look for security, docs, test and package problems, and one that suggests
  ideas. Ten of their suggestions were accepted, and the factory built them.

### 11. Setup for others

- **Working:** The factory is installed in TestIdea's repo. That copy built a task by itself on December
  26, 2026, from the issue to a reviewed pull request. But its agents loaded too late, so general agents
  used their instructions.
- **Working:** On December 27, 2026, that copy was updated to the newest version.
- **Tried on a copy only:** Taking the factory out of TestIdea again. All of the app's tests still passed.
- **Built, not tried:** Nobody but Claude has [installed it](install.md) yet, and `factory doctor`
  hasn't found a real problem in another project yet.
- **Not built:** A license that lets others use it.

### 12. Full-size app

- **Working:** A second idea grew TestIdea into [a planner for a whole
  semester](#the-two-apps-from-an-idea). The owner added a task on a phone, and it was still there after
  closing the page. The rest was only tried in one browser on a computer.

### 13. Specialists

- **Working:** The [original 32 specialists](specialists.md#the-list) each completed a real task.
  Five newer roles and the revised instructions still need live evaluation.
- **Working:** The planner picks by itself. On December 27, 2026, three tasks in TestIdea named no
  specialist. For a new view with bars, it picked the page builder and the chart maker, and for a page
  that has to stay quick with 5,000 tasks, the speed fixer. For a file for calendar apps it picked none,
  because none fits.
- **Working:** A project's [own changes to them](your-specialists.md). TestIdea has its own rules for
  two specialists. In one of those tasks, the builder and the reviewer were given the rules for the
  page builder. Of the four checks, the reviewer tried two in full and two
  only in part. TestIdea also has a skill of its own, and it isn't known if the builder opened it. Since
  then, both agents have to say what they used.
- **Working:** `factory report` [compares tasks with and without a
  specialist](specialists.md#with-and-without-a-specialist). There are too few tasks without one to
  learn anything from it yet.
- **Built, not tried on a real project:** [Tools that search for the best model](experiments.md). They
  were used twice on real public data, with [handwritten digits](../examples/digits/README.md) and [the
  alcohol of a wine](../examples/wine/README.md), but not on a graphics card.
- **Not built:** Machine learning on a real project.

## What comes next

A last look at the code and the guides. Then the owner makes this repo public.

Phase 7 is done when a change that the factory suggested raises its score. Another test makes sense
once reviews have shown more mistakes to learn from. Phase 11 waits for a license.

## The numbers so far

For this repo only, on December 27, 2026 at about 7:30 PM Pacific time:

- **77 tasks** got a finished pull request, in four days and thirteen runs. All of them
  are merged. Three earlier tasks aren't counted, because they are older than the run log.
- **57 of the 77** were approved at the first review. The reviewer sent the others back at least once.
- **35 minutes** is the average working time for a task. The quickest took 3 minutes and the longest
  183. Half took 21 minutes or less.
- **Three** came back to the owner: [one](https://github.com/SolomonBell/software-factory/issues/12) after
  a third review without approval,
  [one](https://github.com/SolomonBell/software-factory/issues/218) with questions about where to get its
  data, and [one](https://github.com/SolomonBell/software-factory/issues/225) because it couldn't reach a
  website that it needed. All three were finished after an answer.

`factory report` and `factory dashboard` count this from the run log, and [the report's
rules](how-it-works.md#how-the-report-counts-time-and-first-tries) say how. The merged pull requests
were counted on GitHub, and the last point in the log by hand.

The tasks were small and clearly described, and Claude wrote most of the descriptions too.
So these numbers say little about vague or big tasks.

This is the top of the page that `factory dashboard` makes. Its "Back to the owner" counts only the
tasks that still wait there:

<img src="images/dashboard.png" width="640" alt="The dashboard page on December 27, 2026: 77 tasks with a pull request, 0 back to the owner, 0 unfinished, 35 minutes on average, 74 percent approved at the first review, finished tasks per day and time per step">

## The two apps from an idea

The factory built an [idea](ideas.md) twice, both times with TestIdea:

| | First version | Full-size version |
| --- | --- | --- |
| What it is | A list of tasks by day | A planner for a whole semester, with lists, repeating tasks, search, a month view and use without internet |
| Steps | 7 | 10 |
| Steps that the reviewer sent back | 2, once each | 3, once each |
| Automatic tests at the end | 84 | 261 |
| Hidden stories that passed the first time | 12 of 12 | 12 of 12 |
| Time to build, after the plan was approved | About 50 minutes | About two and a half hours, with a wait of 47 minutes for Claude's usage limit |

Claude also did the owner's part, with the owner's permission. It made up both ideas, approved both
plans, tried both versions in a browser and merged them. So it isn't proven yet how well this works
with someone's own idea.

## One real task, step by step

This is [task 117](https://github.com/SolomonBell/software-factory/issues/117), from
December 26, 2026, with the times in Pacific time. The factory built it at the same time as
two others.

1. **The task.** `factory doctor`, a command that checks a project's setup, should notice
   when somebody forgot to put the factory's files on GitHub.
2. **9:02 AM, the plan.** The planner read the code and wrote a short plan on the issue. It
   called the task small, so a lighter Claude model got to build it.
3. **9:07 AM, the build.** The builder wrote the code, its tests and the guide's new part.
4. **9:12 AM, the checks.** The run started all tests itself, and looked for passwords and
   for changes to protected files.
5. **9:15 AM, the review.** The reviewer tried the command in throwaway projects and approved.
6. **9:21 AM, the pull request.** [It](https://github.com/SolomonBell/software-factory/pull/122)
   explains what changed, how each point was checked and one small gap that no test guards.
7. **The yes.** It was merged after GitHub had repeated the tests.

Not every task goes this smoothly. For [task 140](https://github.com/SolomonBell/software-factory/issues/140),
the reviewer found private files that the new check never looked at, and sent the work back.
