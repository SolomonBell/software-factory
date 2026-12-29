# Set up the schedule

Nothing runs on a schedule until both of these steps are done.

## 1. Choose the hours

Create a file called `schedule.toml` in your project's main folder, with this text:

```toml
timezone = "America/New_York"
start = "23:00"
end = "07:00"
weekly_reset_day = "Sunday"   # shown at claude.ai/settings/usage
weekly_reset_time = "19:00"
tasks_per_night = 2           # early in the week
unlimited_nights = 2          # the last days before the reset have no limit
```

These are example values, so change them to yours. `timezone` is a name from
[this list](https://en.wikipedia.org/wiki/List_of_tz_database_time_zones). `end` is when
the last task may start, so a task can finish a little later. `unlimited_nights = 0` always
keeps the limit, and `tasks_per_night = 0` runs only on the unlimited nights.

For a week off, add the last day of it, without quotes:

```toml
nonstop_until = 2026-12-31
```

Through that day the factory may start tasks at any hour, with no limit. The next
day the normal hours and limits count again by themselves. The scheduled task below
also has to start runs at those hours. A `pause` issue still stops everything.

To let a run build two or three tasks at the same time, add this:

```toml
tasks_at_once = 3
```

It does so only if their plans share no file. The README and `docs/commands.md` are left
out of that, unless two plans change the same section. Several at once finish sooner but use as much of
your allowance. Each counts towards `tasks_per_night`. The number can be 1, 2 or 3, and without the line
it is 1. An idea for a whole app is always built alone.

After changing the hours, check the next seven nights. Go to your project's main folder in a
terminal where the [virtual environment is active](install.md#1-run-the-command):

```sh
factory schedule
```

On Windows, Python has no list of time zones of its own. If the command says so, run
`pip install tzdata`, which is free. This wasn't tried on Windows yet.

On the afternoon of Monday 2027-01-04, the example settings give:

```text
Monday 2027-01-04, 23:00 to 07:00 America/New_York, 2 tasks
Tuesday 2027-01-05, 23:00 to 07:00 America/New_York, 2 tasks
Wednesday 2027-01-06, 23:00 to 07:00 America/New_York, 2 tasks
Thursday 2027-01-07, 23:00 to 07:00 America/New_York, 2 tasks
Friday 2027-01-08, 23:00 to 07:00 America/New_York, no limit
Saturday 2027-01-09, 23:00 to 07:00 America/New_York, no limit
Sunday 2027-01-10, 23:00 to 07:00 America/New_York, 2 tasks
```

Each night is named by the day it starts, and its limit is the one at that moment. The list
shows only the schedule, not a pause or whether the scheduled task below is switched on.

The file counts once it is in `main`. For a later change, first run `git switch main` and
`git pull` in your project. If you protected `main`, get the change there with the same lines
as [after an update](install.md#update-the-files). Only change the commit message.

## 2. Create the scheduled task

1. Add the labels `ready`, `needs-owner` and `pause` to the repo on GitHub. If you come from
   the [install guide](install.md#2-finish-the-setup), you already did.
2. At [claude.ai/code/routines](https://claude.ai/code/routines), create a task
   for your project with an hourly schedule and this prompt:

   ```text
   Run /run-queue. If the run was started with the text "now", run
   /run-queue now instead.
   ```

3. Edit it and choose the **Custom** schedule, so it only starts during your
   hours. For the example above, `7 0-6,23 * * *` with your time zone: at minute 7 of
   each hour from 0 to 6 and at 23.
4. Remove every connector it doesn't need.
5. Keep [usage credits](https://claude.ai/settings/usage) off. With them on, runs
   continue past your limit and cost money.

The **Run now** button starts a run at once, but it follows the schedule unless
you enter the text `now`. The switch at the top of the task turns the schedule
off completely.

## Recover an interrupted run

A new scheduled invocation uses the run log and the pushed branch to resume work.
For local foreground coordinators, the optional [recovery supervisor](recovery.md)
can detect a crashed process and retry before the next scheduled invocation.
