"""Runs git and turns its failures into one kind of error."""

import subprocess
from pathlib import Path

from software_factory.errors import FactoryError


class GitError(FactoryError):
    """Git failed, so nothing was checked or saved."""


def run(root: Path, *args: str, input: str = "") -> str:
    result = subprocess.run(
        ["git", *args], cwd=root, capture_output=True, input=input.encode()
    )
    if result.returncode:
        raise GitError(result.stderr.decode(errors="replace").strip())
    return result.stdout.decode(errors="replace")
