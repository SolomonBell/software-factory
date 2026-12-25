# Update the factory in a project where it is installed

## Goal

`factory install` copies the factory's files into another project once. When the factory gets better, there must be an easy way to bring those projects up to date. The owner's own changes must never get lost, whatever happens.

## Done means

- `factory install FOLDER --update` replaces files that are still exactly as an earlier install or update wrote them, and adds new ones. `--test` isn't needed for it
- To know that, the install also writes a small file in `.claude/` that lists what it wrote, with a checksum for each file. An update keeps that list up to date, so that the next update works too
- A file that the owner changed is never overwritten. The command lists those files and leaves them as they are. The same goes for a file of the owner that has the name of a new one, and for a file that is now a link to somewhere else
- A file that the owner deleted is listed and not brought back
- Files that the factory no longer has are listed, not deleted
- It also lists the files that it replaced or added. In all of these cases it exits with 0
- `factory.toml` is never changed by an update, even if it isn't valid any more
- An update when everything is up to date changes no file and says so
- Without the list of written files, or with a damaged one, it refuses with exit code 1, explains why and changes nothing
- If something fails halfway, such as a full disk, it says so with exit code 1, and the files are as they were before, with nothing left over
- `docs/install.md` explains it, and still says that no run has been tested in another repo yet
- Tests cover all of this

## Do not touch

- It doesn't run git and doesn't contact GitHub
- `.claude/` and `.github/` in this repo
- No packages
