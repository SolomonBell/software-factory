# Show totals in factory report

## Goal

`factory report` lists each task. Add totals below the table, so it is easy to see how much fits in one night.

## Done means

- Below the table, a line shows how many tasks have a pull request, how many went back to the owner and how many are unfinished
- Another line shows the average working time of the tasks that have a pull request, in minutes. If there are none, the line is left out
- The table itself stays as it is, and an empty log still says that it is empty
- The README's description of `factory report` mentions the totals
- Tests cover all of this

## Do not touch

Don't change what the run log stores.
