"""Finds the specialists: extra instructions for one narrow kind of work.

Each one is a file with a part for the builder and a part for the reviewer. It can have
a folder with skills, which the builder opens only when it needs them. They come with
the factory command, so a task can't change them. A project can add rules, checks,
skills and specialists of its own, in factory.toml and .specialists. No task may
change those either.
"""

import re
from dataclasses import dataclass, replace
from pathlib import Path

from software_factory import settings
from software_factory.errors import FactoryError

PACKAGE = Path(__file__).parent
# More would be a pile of rules instead of a specialist.
MOST = 2
READERS = ("builder", "reviewer")
# Works although something in the project is wrong, because it is another folder.
LIST = "Outside of the project's folder, `factory specialists` lists the factory's own"
SHARED = "shared"  # The folder with the rules for all of them.
NAME = r"[a-z]+(?:-[a-z]+)*"
ORDER = (
    "If something here clashes, this order decides: first your own rules, then the "
    "task and its plan, then what the owner added for this project, then the "
    "specialist, and last the rules for every specialist."
)
PARTS = r"## Build\n\n(?P<builder>\S.*?)\n\n## Review\n\n(?P<reviewer>\S.*)\n"
FORM = re.compile(
    rf"---\nname: (?P<name>{NAME})\nuse: (?P<use>\S[^\n]*)\n---\n\n{PARTS}", re.DOTALL
)
SHARED_FORM = re.compile(PARTS, re.DOTALL)
SKILL_FORM = re.compile(r"---\nuse: (?P<use>\S[^\n]*)\n---\n\n\S.*\n", re.DOTALL)


class SpecialistError(FactoryError):
    """A specialist doesn't exist, or its file can't be read."""


@dataclass(frozen=True)
class Specialist:
    name: str
    use: str  # When the planner should pick it.
    builder: str
    reviewer: str
    skills: tuple[tuple[str, str, Path], ...] = ()  # Name, when to read it, its file.
    changes: settings.Changes = settings.Changes()


def folder() -> Path:
    """The factory's own .claude folder, packed or in a clone."""
    packed = PACKAGE / "claude"
    # With `pip install -e`, the files are only where this repo uses them.
    return packed if packed.is_dir() else PACKAGE.parents[1] / ".claude"


def load(path: Path | None = None) -> dict[str, Specialist]:
    """The factory's own specialists by name, in the order of the alphabet."""
    path = path or folder() / "specialists"
    _refuse_odd_files(path)
    found = {file.stem: _read(file) for file in sorted(path.glob("*.md"))}
    return with_skills(found, path)


def for_project(root: Path) -> dict[str, Specialist]:
    """The specialists that a project can use, with what it changed about them."""
    found = load()
    own = root / settings.OWN
    _refuse_odd_files(own)
    if (own / SHARED).exists():
        raise SpecialistError(f"{settings.OWN} can't have a folder called {SHARED}")
    for file in sorted(own.glob("*.md")):
        if file.stem in (*found, SHARED):
            raise SpecialistError(
                f"the factory uses the name {file.stem} itself. Give the specialist in "
                f"{settings.OWN} another name"
            )
        found[file.stem] = _read(file)
    found = with_skills(found, own)
    if not (root / settings.FILENAME).exists():
        return found
    changes = settings.load(root).specialists
    _refuse_unknown(found, list(changes))
    return {
        name: replace(one, changes=changes.get(name, one.changes))
        for name, one in found.items()
    }


def _refuse_odd_files(path: Path) -> None:
    """Say what would be left out in silence, or could change without being noticed."""
    if path.is_symlink() or (path.exists() and not path.is_dir()):
        raise SpecialistError(f"{path.name} must be a folder, and not a link")
    for file in sorted(path.rglob("*")):
        name = file.relative_to(path)
        if file.name == ".DS_Store" and file.is_file() and not file.is_symlink():
            continue  # A Mac makes it by itself.
        if file.is_symlink():
            raise SpecialistError(
                f"{name.as_posix()} is a link. Put the file itself there"
            )
        is_page = file.is_file() and file.suffix == ".md" and len(name.parts) <= 2
        is_page = is_page and not file.name.startswith(".")
        if not is_page and not (file.is_dir() and len(name.parts) == 1):
            raise SpecialistError(
                f"{name.as_posix()} is in the wrong place or has the wrong name. A "
                "specialist is NAME.md, and a skill is NAME/NAME-OF-THE-SKILL.md"
            )


def _text(file: Path) -> str:
    try:
        text = file.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as error:
        raise SpecialistError(f"can't read {file.name}: {error}") from None
    return text.rstrip() + "\n"


def _read(file: Path) -> Specialist:
    match = FORM.fullmatch(_text(file))
    if not match:
        raise SpecialistError(
            f"{file.name} needs --- lines around a name and a use, then ## Build and "
            "## Review, each with an empty line above and below. If it is a skill, "
            "move it into the folder of its specialist"
        )
    if match["name"] != file.stem:
        raise SpecialistError(
            f"{file.name} calls itself {match['name']}. The name in the file and the "
            "file's name must be the same"
        )
    return Specialist(**match.groupdict())


def with_skills(found: dict[str, Specialist], path: Path) -> dict[str, Specialist]:
    """Add the skills in this folder. One with a known name takes its place."""
    found = dict(found)
    for file in sorted(path.glob("*/*.md")):
        owner = file.parent.name
        if owner == SHARED:
            continue
        if owner not in found:
            raise SpecialistError(
                f"{owner}/{file.name} belongs to no specialist. Its folder must "
                f"have the name of one. {LIST}"
            )
        match = SKILL_FORM.fullmatch(_text(file))
        if not match:
            raise SpecialistError(
                f"{owner}/{file.name} needs a line with ---, a line such as "
                "`use: A column holds dates.`, another line with ---, an empty line "
                "and then its text"
            )
        one = found[owner]
        others = [skill for skill in one.skills if skill[0] != file.stem]
        skills = sorted([*others, (file.stem, match["use"], file.resolve())])
        found[owner] = replace(one, skills=tuple(skills))
    return found


def choices(found: dict[str, Specialist]) -> str:
    """What the planner picks from."""
    usable = [one for one in found.values() if not one.changes.off]
    return "\n".join(f"{one.name}: {one.use}" for one in usable)


def instructions(found: dict[str, Specialist], names: list[str], reader: str) -> str:
    """What this reader gets for a task with these specialists."""
    check(found, names)
    file = folder() / "specialists" / SHARED / "rules.md"
    shared = SHARED_FORM.fullmatch(_text(file))
    if not shared:
        raise SpecialistError(f"{SHARED}/rules.md needs ## Build and ## Review")
    parts = [ORDER, f"for every specialist\n\n{shared[reader]}"]
    return "\n\n".join(parts + [_part(found[name], reader) for name in names])


def _part(one: Specialist, reader: str) -> str:
    text = f"{one.name}\n\n{getattr(one, reader)}"
    if reader == "builder" and one.skills:
        lines = "\n".join(f"- {name}: {use} {file}" for name, use, file in one.skills)
        text += f"\n\nSkills. Read the file of each one that the task needs:\n\n{lines}"
    added = one.changes.rules if reader == "builder" else one.changes.checks
    if added:
        lines = "\n".join(f"- {line}" for line in added)
        text += f"\n\nFrom the owner of this project, for the {one.name}:\n\n{lines}"
    return text


def check(found: dict[str, Specialist], names: list[str]) -> None:
    check_names(names)
    _refuse_unknown(found, names)
    if off := [name for name in names if found[name].changes.off]:
        raise SpecialistError(f"{settings.FILENAME} switches off {', '.join(off)}")


def check_names(names: list[str]) -> None:
    """What can be checked without knowing the project's own specialists."""
    if len(names) > MOST:
        raise SpecialistError(f"a task can have at most {MOST} specialists")
    if len(set(names)) < len(names):
        raise SpecialistError("the same specialist is named twice")
    if wrong := [name for name in names if not re.fullmatch(NAME, name)]:
        raise SpecialistError(f"not a specialist's name: {', '.join(wrong)}")


def _refuse_unknown(found: dict[str, Specialist], names: list[str]) -> None:
    if unknown := [name for name in names if name not in found]:
        raise SpecialistError(
            f"there is no specialist called {', '.join(unknown)}. {LIST}"
        )
