# Find the code that no test runs

## Goal

An agent will improve the tests. It needs to know where tests are missing. Many test tools can write a coverage report in the LCOV format, for Python and for JavaScript, so one command can work for most projects.

## Done means

- `factory untested REPORT` reads an LCOV file and lists the files with lines that no test ran, those with the most such lines first, and then by name. Files that were run completely are left out of the list
- For each file, a line starts with the file's name and says how many lines were not run, of how many, and the share of lines that were run, such as `src/a.js: 28 of 40 lines not run, 30% run`. The share is rounded down, so that only a complete file has 100%
- On one line below it, the lines that were not run are shown as ranges such as `12-18` and `20`. Lines that the report doesn't mention, such as comments, don't break a range, but a line that was run does
- `--limit 10` sets how many files are shown, and 10 is also the default. It must be a whole number of 1 or more. A line that starts with `Total:` has the same three numbers for all files, also the hidden and the complete ones. If files are hidden, the output says how many
- If the same file is in the report several times, also written as `./src/a.js` or `src//a.js`, the results are added up: a line counts as run if it was run in any part. Totals written in the report itself are not used
- It reads what Node and Python's `coverage` really write: a `DA` line can have a checksum as a third part, there can be comments, blank lines, Windows line endings and a byte order mark, and records that the command doesn't need are skipped
- These give a clear error on one line with exit code 1, and nothing on standard output: a file that can't be opened, text that isn't UTF-8 or isn't an LCOV report, numbers that aren't valid or have thousands of digits, a report that was cut off in the middle of a file, and a report without any lines. If a line is wrong, the error says which, such as `line 2`
- A file name with an odd line break can't look like another line of the output
- `docs/commands.md` or the README shows how to make a report with Node's own test runner (`--test-reporter=lcov`) and with `coverage` for Python (`coverage lcov`), and says that a line that was run isn't always a line that was checked
- Tests cover all of this

## Do not touch

- It only reads the report. It doesn't run tests
- No new packages in this project
