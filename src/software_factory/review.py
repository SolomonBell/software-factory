"""Finds out if the work changed while it was reviewed.

The reviewer gets a copy without a connection to GitHub. Afterwards the work must still
be the commit that the copy was made from. A reviewer can run commands, so nothing here
stops it from writing files. It makes sure that such a change is found.
"""

from pathlib import Path

from software_factory import git
from software_factory.errors import FactoryError


class ReviewError(FactoryError):
    """The work can't be copied. Says why."""


def copy(root: Path, folder: Path) -> str:
    """Copy the last commit to a new folder. Gives the commit."""
    if folder.exists():
        raise ReviewError(f"{folder} exists already")
    if _is_unfinished(root):
        raise ReviewError("some work is not committed, so the copy would lack it")
    commit = git.run(root, "rev-parse", "HEAD").strip()
    folder.mkdir(parents=True)
    git.run(folder, "init", "--quiet")
    source = str(root.resolve())
    # What the work gets compared with, such as origin/main, has to be there too.
    git.run(
        folder,
        # Git would write down in two places where the original is.
        *("-c", "core.logAllRefUpdates=false"),
        *("fetch", "--quiet", "--no-write-fetch-head", "--update-shallow"),
        *(source, commit),
        "+refs/remotes/origin/*:refs/remotes/origin/*",
    )
    git.run(folder, "checkout", "--quiet", "-B", "review", commit)
    return commit


def problems(root: Path, branch: str, commit: str) -> list[str]:
    """What is different from the commit of the branch that was reviewed."""
    found = []
    current = git.run(root, "branch", "--show-current").strip()
    if current != branch:
        found.append(f"{current or 'no branch'} is checked out, not {branch}")
    head = git.run(root, "rev-parse", "HEAD").strip()
    if head != commit:
        found.append(f"the work is now commit {head[:10]}, not {commit[:10]}")
    if _is_unfinished(root):
        found.append("some files were changed and not committed")
    line = git.run(root, "ls-remote", "origin", f"refs/heads/{branch}").split()
    if not line:
        found.append(f"{branch} is not on GitHub")
    elif line[0] != commit:
        found.append(f"{branch} on GitHub is at {line[0][:10]}, not {commit[:10]}")
    return found


def _is_unfinished(root: Path) -> bool:
    # Someone's own settings for git could hide new files.
    return bool(git.run(root, "status", "--porcelain", "--untracked-files=all").strip())
