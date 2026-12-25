"""Runs git and turns its failures into one kind of error."""

import subprocess
from pathlib import Path


class GitError(Exception):
    """Git failed, so nothing was checked."""


def run(root: Path, *args: str) -> str:
    result = subprocess.run(["git", *args], cwd=root, capture_output=True)
    if result.returncode:
        raise GitError(result.stderr.decode(errors="replace").strip())
    return result.stdout.decode(errors="replace")
