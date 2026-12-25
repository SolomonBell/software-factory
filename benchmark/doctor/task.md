# Add factory doctor to check a project's setup

## Goal

When a project is not set up right, the factory stops with an error in the middle of the night. `factory doctor` finds the problem before that. The owner must be able to trust it: a wrong alarm about a project that works is as bad as a missed problem.

## Done means

- `factory doctor` checks the current folder or a given one, and prints one line per check. A line that starts with `ok:` goes to standard output. One that starts with `error:` goes to standard error, and says what is wrong and how to fix it
- It checks that the folder is the top of a git repo, that it has a remote called origin (if not, it shows `git remote add`), that `origin/main` is there, that `factory.toml` is valid, that git has a name and an email for commits, and that the programs in the test command can be found
- If there is a `schedule.toml`, it checks that too. If there is none, one line says that nothing runs on a schedule, and that isn't an error
- All checks run even if an earlier one fails, also in an empty folder and on a computer without git, so there are always equally many lines. The command exits with 1 if any check failed
- Every program in the test command counts, not only the first: after `&&`, `||`, `;`, `|` or a new line, in brackets, after `if` and `then`, and after variables such as `CI=1`. A script in the project such as `./run.sh` must be there, and it must be possible to run it. The line names each program that is missing
- Text in quotes, comments and files that output goes to are not programs. What the shell has built in is there
- Some commands can't be checked without running them, such as what comes after `. venv/bin/activate` or `cd sub`, a program that an earlier part of the command creates, or a name in a variable. That is not an error
- An address of origin can contain a password, so the address is never shown
- It changes nothing and doesn't run the test command
- The README shows the command
- Tests cover each check, both passing and failing

## Do not touch

Don't fix anything automatically.
