# Set up the schedule

Nothing runs on a schedule until both of these steps are done.

## 1. Choose the hours

Add a `schedule.toml` to the root of this repo:

```toml
timezone = "America/New_York"
start = "23:00"
end = "07:00"
weekly_reset_day = "Sunday"   # shown at claude.ai/settings/usage
weekly_reset_time = "19:00"
tasks_per_night = 2           # early in the week
unlimited_nights = 2          # the last days before the reset have no limit
```

These are example values. `end` is when the last task may start, so a task can
finish a little later. `unlimited_nights = 0` always keeps the limit, and
`tasks_per_night = 0` runs only on the unlimited nights.

## 2. Create the scheduled task

1. Add the labels `ready`, `needs-owner` and `pause` to the repo.
2. At [claude.ai/code/routines](https://claude.ai/code/routines), create a task
   for this repo with an hourly schedule and this prompt:

   ```text
   Run /run-queue. If the run was started with the text "now", run
   /run-queue now instead.
   ```

3. Edit it and choose the **Custom** schedule, so it only starts during your
   hours. For the example above, `7 0-6,23 * * *` with your time zone.
4. Remove every connector it doesn't need.
5. Keep [usage credits](https://claude.ai/settings/usage) off. With them on, runs
   continue past your limit and cost money.

The **Run now** button starts a run at once, but it follows the schedule unless
you enter the text `now`. The switch at the top of the task turns the schedule
off completely.
