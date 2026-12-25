# Fix three rare problems in factory check

## Goal

`factory check` shows a project's settings. Three unusual cases make it unclear or make it crash, so fix them. They were found when the command was reviewed.

## Done means

- `Priority` says "the default" only when the file leaves the priority out, not when the file sets it to 100
- A protected path that contains a line break can't look like a separate path or setting in the output
- An unusual character in a setting can't crash the command on a computer that doesn't use UTF-8 text. For example, it works with `PYTHONIOENCODING=ascii`
- The output for every other file stays exactly as it is now
- A test covers each case

## Do not touch

Don't change which settings files are valid.
