# Add factory init to set up a new project

## Goal

Connecting a project means writing its `factory.toml` by hand. `factory init` should write a starter file, so that connecting a project is quick and hard to get wrong.

## Done means

- `factory init --test "npm test"` writes a `factory.toml` in the current folder, and `factory init path/to/project --test "npm test"` writes it in that folder
- The project's name defaults to the folder's name, and `--name` changes it
- The new file protects `factory.toml` and `.github/**`, and has short comments that explain each setting
- The new file passes `factory check`, including when the name or the test command contains quotes or backslashes
- If the folder already has a `factory.toml`, the command leaves it unchanged, says so and exits with 1
- The README's section on connecting a project shows the command
- Tests cover all of this

## Do not touch

Don't guess the test command. If `--test` is missing, the command should say that it is needed.
