# Add a web app starter to factory new

## Goal

Ideas that people open in a browser or on a phone need a different start than a Python tool. Extend `factory new` with a web starter.

## Done means

- `factory new my-app --kind web` creates a small web page that works on a phone, using plain HTML, CSS and JavaScript with no build step
- It comes with one passing test that uses Node's built-in test runner, a README, a `.gitignore` and a `factory.toml`
- In the new folder, the test command from its `factory.toml` succeeds, and the folder passes `factory check`
- The page has a title, fits a narrow screen, can be used with a keyboard and works in light and dark mode
- `factory new my-app` without `--kind` still creates the Python project
- The README explains both kinds
- Tests cover all of this. A test that needs Node is skipped with a clear reason where Node is missing, and runs on GitHub

## Do not touch

- No packages from npm
- This builds on issue 12. If `factory new` is not on the main branch yet, stop and say so
