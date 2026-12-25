# Install the factory in a project that has its own factory.toml

## Goal

`factory install` refuses a project whose `factory.toml` differs from the one it would write. That includes every project made by `factory new` that has a `setup` command. So the factory's own starter project can't be connected to the factory without a workaround.

## Done means

- `factory new my-app`, `git init my-app` and `factory install my-app` work one after the other, for both kinds of project, and the result passes `factory check`
- An existing `factory.toml` that is valid is kept exactly as it is, also its comments, line endings and time of change. The command says that it kept the file, and doesn't list it among the files it wrote
- One that isn't valid is refused, with every reason that `factory check` gives, and nothing is changed
- Other files that are there with other content are still refused and listed, and nothing is changed
- `--test` is only needed if there is no `factory.toml`. Without either, the command says what to add, and changes nothing
- If there is a `factory.toml`, `--test` and `--name` are both refused, also when they match the file, because the file is what counts. The error names each option that was given
- A folder or a broken link in place of `factory.toml` is not taken for a missing file. It is refused, and nothing is changed or written through the link
- Installing again when everything is there changes nothing and says so. A missing file is written again
- `--update` works as before after an install that kept the file, and still never changes `factory.toml`
- `docs/install.md` describes this and no longer calls an edited `factory.toml` a file that is in the way
- Tests cover all of this

## Do not touch

- The protected files of this repo
- No packages
