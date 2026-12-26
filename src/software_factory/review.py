"""Makes sure that a review can't change the work it judges.

The reviewer gets a copy without a connection to GitHub. Afterwards the work must still
be the commit that the copy was made from. A reviewer can run commands, so nothing here
stops it from writing files. It makes sure that such a change is found.
"""

from pathlib import Path

from software_factory import git


class ReviewError(Exception):
    """The work can't be copied. Says why."""


def copy(root: Path, folder: Path) -> str:
    """Copy the last commit to a new folder. Gives the commit."""
    if folder.exists():
        raise ReviewError(f"{folder} exists already")
    if git.run(root, "status", "--porcelain").strip():
        raise ReviewError("some work is not committed, so the copy would lack it")
    commit = git.run(root, "rev-parse", "HEAD").strip()
    folder.mkdir(parents=True)
    git.run(folder, "init", "--quiet")
    source = str(root.resolve())
    # What the work gets compared with, such as origin/main, has to be there too.
    git.run(
        folder,
        *("fetch", "--quiet", "--update-shallow", source, commit),
        "+refs/remotes/origin/*:refs/remotes/origin/*",
    )
    git.run(folder, "checkout", "--quiet", "-B", _branch(root) or "review", commit)
    return commit


def problems(root: Path, commit: str) -> list[str]:
    """What is different from the commit that was reviewed."""
    found = []
    head = git.run(root, "rev-parse", "HEAD").strip()
    if head != commit:
        found.append(f"the work is now commit {head[:10]}, not {commit[:10]}")
    if git.run(root, "status", "--porcelain").strip():
        found.append("some files were changed and not committed")
    branch = _branch(root)
    if not branch:
        found.append("no branch is checked out")
        return found
    line = git.run(root, "ls-remote", "origin", f"refs/heads/{branch}").split()
    if line and line[0] != commit:
        found.append(f"{branch} on GitHub is at {line[0][:10]}, not {commit[:10]}")
    return found


def _branch(root: Path) -> str:
    """The branch that is checked out, or nothing."""
    return git.run(root, "branch", "--show-current").strip()
