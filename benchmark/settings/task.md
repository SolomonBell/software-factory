# Explain a project's settings in factory check

## Goal

`factory check` only says that a project's settings are valid. It should also show what it found, in plain words, so a beginner can see whether the factory understood their file.

## Done means

- After the line that says the settings are valid, `factory check` shows the priority, the setup command, the test command, the protected paths and the style
- A setting that was left out is shown as not set, or with the default that applies
- The first line of the output stays as it is now
- An invalid file still prints only its errors and exits with 1
- Tests cover a full file and a minimal one

## Do not touch

The rules for what counts as a valid file.
