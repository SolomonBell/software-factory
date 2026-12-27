"""Finds the specialists: extra instructions for one narrow kind of work.

Each one is a file with a part for the builder and a part for the reviewer. They come
with the factory command and not from the project, so a task can't change them.
"""

import re
from dataclasses import dataclass
from pathlib import Path

from software_factory.errors import FactoryError

PACKAGE = Path(__file__).parent
# More would be a pile of rules instead of a specialist.
MOST = 2
READERS = ("builder", "reviewer")
FORM = re.compile(
    r"---\nname: (?P<name>[a-z]+(?:-[a-z]+)*)\nuse: (?P<use>\S[^\n]*)\n---\n"
    r"\n## Build\n\n(?P<builder>\S.*?)\n\n## Review\n\n(?P<reviewer>\S.*)\n",
    re.DOTALL,
)


class SpecialistError(FactoryError):
    """A specialist doesn't exist, or its file can't be read."""


@dataclass(frozen=True)
class Specialist:
    name: str
    use: str  # When the planner should pick it.
    builder: str
    reviewer: str


def folder() -> Path:
    """The factory's own .claude folder, packed or in a clone."""
    packed = PACKAGE / "claude"
    # With `pip install -e`, the files are only where this repo uses them.
    return packed if packed.is_dir() else PACKAGE.parents[1] / ".claude"


def load(path: Path | None = None) -> dict[str, Specialist]:
    """All specialists by name, in the order of the alphabet."""
    path = path or folder() / "specialists"
    return {file.stem: _read(file) for file in sorted(path.glob("*.md"))}


def _read(file: Path) -> Specialist:
    found = FORM.fullmatch(file.read_text(encoding="utf-8"))
    if not found:
        raise SpecialistError(
            f"{file.name} needs a name and a use, then ## Build and ## Review"
        )
    if found["name"] != file.stem:
        raise SpecialistError(f"{file.name} calls itself {found['name']}")
    return Specialist(**found.groupdict())


def choices(found: dict[str, Specialist]) -> str:
    """What the planner picks from."""
    return "\n".join(f"{one.name}: {one.use}" for one in found.values())


def instructions(found: dict[str, Specialist], names: list[str], reader: str) -> str:
    """What this reader gets for a task with these specialists."""
    check(found, names)
    return "\n\n".join(f"{name}\n\n{getattr(found[name], reader)}" for name in names)


def check(found: dict[str, Specialist], names: list[str]) -> None:
    if len(names) > MOST:
        raise SpecialistError(f"a task can have at most {MOST} specialists")
    if len(set(names)) < len(names):
        raise SpecialistError("the same specialist is named twice")
    if unknown := [name for name in names if name not in found]:
        raise SpecialistError(
            f"there is no specialist called {', '.join(unknown)}. "
            "`factory specialists` lists them"
        )
