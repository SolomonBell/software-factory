# Show which waiting tasks could be built at the same time

## Goal

Two agents should work at once on tasks that touch different files. `factory together` finds out which tasks those are. Two tasks that change the same file at the same time lead to lost work, so it must never miss a clash.

## Done means

- `factory together` reads JSON on stdin: a list of tasks, each with its `number` and the `files` its plan changes, such as `[{"number": 12, "files": ["src/a.py", "docs/**"]}]`
- A file may also be a pattern. Patterns mean exactly the same as in `protected_paths`, also for capital letters. Two patterns clash if any file, even one that doesn't exist yet, could match both
- It prints the largest group of tasks whose files do not overlap, on one line such as `Together: 12, 14`, with the lowest number first. With several of the same size, the one with the lowest task numbers wins, comparing the lowest number first: 1 and 9 win over 2 and 3. The order of the input makes no difference
- Below it, each task that has to wait gets one line for each task of the group it clashes with. The line starts with the waiting task's number, and has the other task's number and a file or pattern that clashes
- A task with no files listed is never put in a group with another, because nobody knows what it changes
- It is exact, and takes only a few seconds for 30 tasks
- Input that does not fit is refused with a clear message and exit code 1, and nothing on standard output: text that isn't JSON or UTF-8, something that isn't a list of such tasks, a missing or unknown key, a number that isn't a whole number of 1 or more (`1.0` and `true` aren't either), a number that comes twice, `files` that isn't a list of texts, and a file that is blank, starts with `/` or contains `..`. All problems are listed at once, one per line
- A file name with a line break or other odd characters can't look like another line of the output
- The README shows the command
- Tests cover all of this

## Do not touch

- It only prints. It starts nothing, and the queue does not use it yet
- No packages
