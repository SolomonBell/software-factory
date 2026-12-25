"""Lists the projects the factory works on, from projects.toml."""

import json
import re
import tomllib
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from software_factory.settings import SettingsError

FILENAME = "projects.toml"
KEYS = {"name", "priority", "paused", "home"}
WORK_KEYS = ("name", "waiting", "last_worked")
# A GitHub owner and repository. Only the repository may have a dot.
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*/([A-Za-z0-9._-]+)")


@dataclass(frozen=True)
class Project:
    name: str
    priority: int
    paused: bool = False
    home: bool = False  # The repo with this list, the schedule and the run log.


@dataclass(frozen=True)
class Work:
    waiting: int  # How many tasks wait.
    last_worked: datetime | None  # None means never.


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


def parse_work(text: str, projects: list[Project]) -> dict[str, Work]:
    """Read what waits in each project, keyed by its name in lower case."""
    try:
        items = json.loads(text)
    except (ValueError, RecursionError) as error:
        raise SettingsError([f"the input is not valid JSON: {error}"]) from None
    if not isinstance(items, list):
        raise SettingsError(["the input must be a list of projects"])

    listed = {project.name.lower() for project in projects}
    problems, work, seen = [], {}, set()
    for number, item in enumerate(items, start=1):
        wrong = _work_problems(item)
        name = item.get("name") if isinstance(item, dict) else None
        if isinstance(name, str):
            key = name.lower()
            if key not in listed:
                wrong.append(f"{name!r} is not in {FILENAME}")
            elif key in seen:
                wrong.append(f"{name!r} is given twice")
            seen.add(key)
            if not wrong:
                work[key] = Work(item["waiting"], _time(item["last_worked"]))
        problems += [f"item {number}: {problem}" for problem in wrong]
    problems += [
        f"{p.name!r} is in {FILENAME} but missing in the input"
        for p in projects
        if p.name.lower() not in seen
    ]
    if problems:
        raise SettingsError(problems)
    return work


def _work_problems(item: object) -> list[str]:
    if not isinstance(item, dict):
        return ["it must be an object with name, waiting and last_worked"]
    problems = [f"{key} is missing" for key in WORK_KEYS if key not in item]
    problems += [f"unknown key {key!r}" for key in item if key not in WORK_KEYS]
    name = item.get("name", "")
    if not isinstance(name, str):
        problems.append(f"name must be text, not {name!r}")
    waiting = item.get("waiting", 0)
    # In Python, True counts as an int, so rule it out by type.
    if type(waiting) is not int or waiting < 0:
        problems.append(f"waiting must be a whole number, 0 or more, not {waiting!r}")
    last = item.get("last_worked")
    if last is not None and _time(last) is None:
        problems.append(
            f"last_worked must be null or a time with a time zone, not {last!r}"
        )
    return problems


def _time(value: object) -> datetime | None:
    """The time in the text, or None if it isn't one with a time zone."""
    if not isinstance(value, str):
        return None
    try:
        found = datetime.fromisoformat(value)
    except ValueError:
        return None
    return found if found.tzinfo else None


def log_name(root: Path, name: str | None) -> str | None:
    """How the run log names a project. The home repo has no name there."""
    if name is None:
        return None
    if not _is_name(name):
        raise SettingsError([f'a project must be like "owner/repo", not {name!r}'])
    is_home = any(p.home and p.name.lower() == name.lower() for p in load(root) or [])
    return None if is_home else name


def urgency(project: Project, last_worked: datetime | None) -> tuple:
    # Never worked on comes first, and None is never compared with a time.
    return (project.priority, last_worked is not None, last_worked or 0)


def pick(projects: list[Project], work: dict[str, Work]) -> Project | None:
    """The project to work on next, or None. The list must be in load's order."""

    ready = [p for p in projects if not p.paused and work[p.name.lower()].waiting]
    # min keeps the first of equals, so the order of the list breaks a tie.
    return min(
        ready,
        key=lambda p: urgency(p, work[p.name.lower()].last_worked),
        default=None,
    )


def why_none(projects: list[Project], work: dict[str, Work]) -> str:
    """Why pick found no project."""
    if all(p.paused for p in projects):
        return "every project is paused"
    if any(work[p.name.lower()].waiting for p in projects):
        return "only paused projects have waiting tasks"
    return "no project has a waiting task"
