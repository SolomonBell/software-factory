"""Checks that a branch leaves the project's protected files alone."""

from pathlib import Path

from software_factory import git, settings


def protected_changes(root: Path, base: str) -> list[str]:
    """List protected files that differ between HEAD and where it left base.

    The rules come from base, so a branch cannot loosen them for itself.
    """
    start = git.run(root, "merge-base", "--end-of-options", base, "HEAD").strip()
    project = settings.loads(git.run(root, "show", f"{start}:{settings.FILENAME}"))
    # Without rename detection, moving a file counts as deleting the original.
    names = git.run(root, "diff", "--name-only", "--no-renames", "-z", start, "HEAD")
    return [name for name in names.split("\0") if name and project.protects(name)]
