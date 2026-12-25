# Show the installed version

## Goal

`factory --version` should say which version of the factory is installed, so people can include it when they report a problem.

## Done means

- `factory --version` prints `factory` followed by the version in `pyproject.toml`, such as `factory 0.1.0`, and exits with 0
- The version number is written in only one place in the repo
- A test covers it

## Do not touch

Other commands should work exactly as before.
