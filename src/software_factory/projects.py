"""Lists the projects the factory works on, from projects.toml."""

import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

from software_factory.settings import SettingsError

FILENAME = "projects.toml"
KEYS = {"name", "priority", "paused", "home"}
# A GitHub owner and repository. Only the repository may have a dot.
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*/([A-Za-z0-9._-]+)")


@dataclass(frozen=True)
class Project:
    name: str
    priority: int
    paused: bool = False
    home: bool = False  # The repo with this list, the schedule and the run log.


def load(root: Path) -> list[Project] | None:
    """The projects in the order to work on them, or None without the file."""
    try:
        data = tomllib.loads((root / FILENAME).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        raise SettingsError([f"{FILENAME} is not valid TOML: {error}"]) from None
    return parse(data)


def parse(data: dict) -> list[Project]:
    problems = [
        f"unknown setting: {key!r}" for key in sorted(data.keys() - {"project"})
    ]
    entries = data.get("project")
    if not isinstance(entries, list) or not entries:
        problems.append("project must be a list of one or more [[project]] entries")
        entries = []

    seen = set()
    for number, entry in enumerate(entries, start=1):
        if isinstance(entry, dict):
            found = _problems(entry, seen)
        else:
            found = ["must be a [[project]] entry"]
        problems += [f"project {number}: {problem}" for problem in found]

    homes = [e for e in entries if isinstance(e, dict) and e.get("home") is True]
    if len(homes) > 1:
        problems.append("only one project can have home = true")

    if problems:
        raise SettingsError(problems)
    found = [Project(**entry) for entry in entries]
    return sorted(found, key=lambda p: (p.paused, p.priority, p.name.lower()))


def _problems(entry: dict, seen: set[str]) -> list[str]:
    """Check one entry, and add its name to the names seen so far."""
    problems = [f"unknown setting: {key!r}" for key in sorted(entry.keys() - KEYS)]

    name = entry.get("name")
    if "name" not in entry:
        problems.append("name is required")
    elif not _is_name(name):
        problems.append(f'name must be like "owner/repo", not {name!r}')
    elif name.lower() in seen:  # GitHub ignores case in names.
        problems.append(f"{name!r} is listed twice")
    else:
        seen.add(name.lower())

    priority = entry.get("priority")
    if "priority" not in entry:
        problems.append("priority is required")
    # In Python, True counts as an int, so rule it out by type.
    elif type(priority) is not int or priority < 1:
        problems.append(f"priority must be a whole number, 1 or more, not {priority!r}")

    for setting in ("paused", "home"):
        value = entry.get(setting, False)
        if type(value) is not bool:
            problems.append(f"{setting} must be true or false, not {value!r}")
    return problems


def _is_name(value: object) -> bool:
    if not isinstance(value, str):
        return False
    match = NAME.fullmatch(value)
    if not match:
        return False
    repo = match[1]
    return repo not in (".", "..") and not repo.lower().endswith(".git")


def text(projects: list[Project]) -> str:
    """One line for each project, in the order given."""
    return "\n".join(
        f"{p.name}, priority {p.priority}"
        f"{', home' if p.home else ''}{', paused' if p.paused else ''}"
        for p in projects
    )


def log_name(root: Path, name: str | None) -> str | None:
    """How the run log names a project. The home repo has no name there."""
    if name is None:
        return None
    if not _is_name(name):
        raise SettingsError([f'a project must be like "owner/repo", not {name!r}'])
    is_home = any(p.home and p.name.lower() == name.lower() for p in load(root) or [])
    return None if is_home else name
