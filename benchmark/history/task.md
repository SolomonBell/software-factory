# Show the history of one task

## Goal

When a task took long or got stuck, the owner should be able to see what happened. `factory history 12` shows the run log for one task.

## Done means

- `factory history 12` lists each step of issue 12 in order, with the date, the time, the run's name and the step
- When a different run picks up the task, a blank line separates it from the run before
- If the log has nothing about that task, the command says so and exits with 1
- Times are in the time zone from `schedule.toml`. If that file is missing, they are in UTC, and the output says which one it used
- The README shows the command
- Tests cover all of this

## Do not touch

Don't change what the run log stores.
