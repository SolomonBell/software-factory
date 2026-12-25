# Show when the factory will work next

## Goal

It is hard to tell from `schedule.toml` what the coming nights will look like. `factory schedule` should show it in plain words, so the owner can check it after changing the hours.

## Done means

- `factory schedule` lists the next seven working nights, one per line, with the day, the date, the hours, the time zone and the task limit for that night, or "no limit"
- If the factory is within its working hours right now, the first line says so
- The limits shown are the ones the queue really uses at the start of each night
- A missing or invalid `schedule.toml` gives the same errors as `factory next`
- The README and docs/schedule.md show the command
- Tests cover all of this with fixed dates, including hours that cross midnight and a night just before the weekly reset

## Do not touch

Don't change how the queue decides when to work.
