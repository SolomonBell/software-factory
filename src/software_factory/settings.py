"""Loads and validates a project's factory.toml."""

import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from software_factory.errors import FactoryError

FILENAME = "factory.toml"

ALLOWED_KEYS = {
    "project": {"name", "priority"},
    "commands": {"setup", "test"},
    "rules": {"protected_paths", "style", "lessons"},
}
CHANGE_KEYS = {"rules", "checks", "off"}  # For each one below [specialists].
# The folder with a project's own specialists and skills. GitHub's check for other
# projects uses a folder called .factory for a moment, so it can't have that name.
OWN = ".specialists"
# These tell agents what to do, so no project has to list them. The folder itself is
# there too, because a link could take its place.
ALWAYS_PROTECTED = (FILENAME, OWN, f"{OWN}/**")
# The builder reads every lesson for every task, so only a few short ones help.
MOST_LESSONS = 10
MOST_LETTERS = 200


class SettingsError(FactoryError):
    """The settings file is missing or invalid. Lists every problem found."""


@dataclass(frozen=True)
class Changes:
    """What a project changes about one specialist."""

    rules: tuple[str, ...] = ()  # For the builder.
    checks: tuple[str, ...] = ()  # For the reviewer.
    off: bool = False


@dataclass(frozen=True)
class Settings:
    name: str
    test: str
    priority: int = 100
    setup: str | None = None
    protected_paths: tuple[str, ...] = ()
    style: str = ""
    lessons: tuple[str, ...] = ()  # From mistakes that the reviewer found.
    specialists: dict[str, Changes] = field(default_factory=dict)  # By name.

    def protects(self, path: str) -> bool:
        """Whether agents must leave this path (relative to the root) alone."""
        parts = []
        for part in path.replace("\\", "/").split("/"):
            if part in ("", "."):
                continue
            if part == "..":
                if not parts:
                    return True  # Outside the project is always off limits.
                parts.pop()
            else:
                parts.append(part)
        clean = "/".join(parts)
        patterns = (*ALWAYS_PROTECTED, *self.protected_paths)
        return any(_matches(clean, pattern) for pattern in patterns)


def load(root: Path) -> Settings:
    try:
        text = (root / FILENAME).read_text(encoding="utf-8")
    except FileNotFoundError:
        raise SettingsError([f"no {FILENAME} in {root}"]) from None
    except UnicodeDecodeError as error:
        raise SettingsError([f"{FILENAME} is not valid TOML: {error}"]) from None
    return loads(text)


def loads(text: str) -> Settings:
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        raise SettingsError([f"{FILENAME} is not valid TOML: {error}"]) from None
    return parse(data)


def parse(data: dict) -> Settings:
    data = dict(data)
    changes, problems = _changes(data.pop("specialists", {}))
    problems = _unknown_keys(data) + problems
    tables = {}
    for table in ALLOWED_KEYS:
        value = data.get(table, {})
        if not isinstance(value, dict):
            problems.append(f"{table} must be a table")
            value = {}
        tables[table] = value
    project, commands, rules = (tables[t] for t in ("project", "commands", "rules"))

    for label, value in [
        ("project.name", project.get("name")),
        ("commands.test", commands.get("test")),
    ]:
        if not _is_text(value):
            problems.append(f"{label} is required and must be text")

    if "setup" in commands and not _is_text(commands["setup"]):
        problems.append("commands.setup must be text")

    priority = project.get("priority", Settings.priority)
    # In Python, True counts as an int, so rule it out by type.
    if type(priority) is not int or priority < 1:
        problems.append("project.priority must be a whole number, 1 or more")

    protected = rules.get("protected_paths", [])
    if not isinstance(protected, list) or not all(_is_text(p) for p in protected):
        problems.append("rules.protected_paths must be a list of paths")

    style = rules.get("style", "")
    if not isinstance(style, str):
        problems.append("rules.style must be text")

    lessons = rules.get("lessons", [])
    problems += _lines_problems("rules.lessons", lessons)

    if problems:
        raise SettingsError(problems)
    return Settings(
        name=project["name"],
        test=commands["test"],
        priority=priority,
        setup=commands.get("setup"),
        protected_paths=tuple(protected),
        style=style,
        lessons=tuple(lessons),
        specialists=changes,
    )


def _changes(table: object) -> tuple[dict[str, Changes], list[str]]:
    """What the project changes about specialists, and what is wrong with it."""
    if not isinstance(table, dict):
        return {}, ["specialists must be a table"]
    found, problems = {}, []
    for name, values in table.items():
        label = f"specialists.{name}"
        if not isinstance(values, dict):
            problems.append(f"{label} must be a table")
            continue
        unknown = sorted(values.keys() - CHANGE_KEYS)
        wrong = [f"unknown setting: {label}.{key}" for key in unknown]
        for key in ("rules", "checks"):
            wrong += _lines_problems(f"{label}.{key}", values.get(key, []))
        off = values.get("off", False)
        if not isinstance(off, bool):
            wrong.append(f"{label}.off must be true or false")
        if not wrong:
            rules, checks = (tuple(values.get(key, [])) for key in ("rules", "checks"))
            found[name] = Changes(rules, checks, off)
        problems += wrong
    return found, problems


def _lines_problems(label: str, lines: object) -> list[str]:
    """What is wrong with a list of short texts that an agent reads for a task."""
    if not isinstance(lines, list) or not all(_is_lesson(line) for line in lines):
        return [
            f"{label} must be a list of texts, each on one line and at most "
            f"{MOST_LETTERS} characters"
        ]
    if len(lines) > MOST_LESSONS:
        return [
            f"{label} has {len(lines)} texts, and {MOST_LESSONS} is the most. "
            "Take out the least useful ones"
        ]
    return []


def _unknown_keys(data: dict) -> list[str]:
    """Catch typos, so a misspelled rule is never silently ignored."""
    problems = []
    for table, value in data.items():
        if table not in ALLOWED_KEYS:
            problems.append(f"unknown section: {table}")
        elif isinstance(value, dict):
            unknown = sorted(value.keys() - ALLOWED_KEYS[table])
            problems += [f"unknown setting: {table}.{key}" for key in unknown]
    return problems


def _is_text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _is_lesson(value: object) -> bool:
    is_short = _is_text(value) and len(value) <= MOST_LETTERS
    return is_short and len(value.splitlines()) == 1


def _matches(path: str, pattern: str) -> bool:
    """Match ** across folders and * or ? within one name."""
    regex = ""
    for token in re.findall(r"\*\*/|\*\*|\*|\?|[^*?]+", pattern):
        regex += {
            "**/": "(?:.*/)?",
            "**": ".*",
            "*": "[^/]*",
            "?": "[^/]",
        }.get(token, re.escape(token))
    # Ignore case, because some file systems treat .GitHub and .github as one.
    return re.fullmatch(regex, path, re.IGNORECASE | re.DOTALL) is not None
