# Add factory new to start a Python project

## Goal

New apps should begin from a small project that already works and has tests. `factory new my-app` creates one, so the factory can start building an idea right away.

## Done means

- `factory new my-app` creates the folder `my-app` with a small Python package, one passing test, a README, a `.gitignore` and a `factory.toml`
- In the new folder, the setup command and then the test command from its `factory.toml` both succeed
- The new folder passes `factory check`
- If the folder exists and isn't empty, the command changes nothing, says so and exits with 1
- A name that can't be used for a Python package is refused with a clear message, and nothing is created
- `factory new` also works when the `factory` command was installed with `pip install .`
- The README shows the command
- Tests cover all of this

## Do not touch

- Python only. Other languages come later
- Don't run git or create anything on GitHub
