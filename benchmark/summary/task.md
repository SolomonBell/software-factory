# Add a morning summary

## Goal

After a night of work, the owner wants one short message: what was built, what needs a decision and what got stuck.

## Done means

- `factory summary` reads GitHub's open issues and pull requests as JSON on stdin, in the same form as `factory next`, and the run log
- It lists the tasks worked on in the last 24 hours in three groups: ready for the owner's yes, waiting for an answer, and unfinished. Each task shows its number and title
- A task ready for a yes also shows the link to its pull request
- Empty groups are left out. If nothing was worked on, it says so in one line
- It also lists open factory pull requests that are older than 24 hours, so none are forgotten
- The README shows the command
- Tests cover all of this with fixed times

## Do not touch

Don't send the summary anywhere. It only prints.
