"""Loads and validates a project's factory.toml."""

import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

FILENAME = "factory.toml"

ALLOWED_KEYS = {
    "project": {"name", "priority"},
    "commands": {"setup", "test"},
    "rules": {"protected_paths", "style", "lessons"},
}
# The builder reads every lesson for every task, so only a few short ones help.
MOST_LESSONS = 10
MOST_LETTERS = 200


class SettingsError(Exception):
    """The settings file is missing or invalid. Lists every problem found."""

    def __init__(self, problems: list[str]):
        self.problems = problems
        super().__init__("; ".join(problems))


@dataclass(frozen=True)
class Settings:
    name: str
    test: str
    priority: int = 100
    setup: str | None = None
    protected_paths: tuple[str, ...] = ()
    style: str = ""
    lessons: tuple[str, ...] = ()  # From mistakes that the reviewer found.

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
        return any(_matches(clean, pattern) for pattern in self.protected_paths)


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
    problems = _unknown_keys(data)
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
    if not isinstance(lessons, list) or not all(_is_lesson(x) for x in lessons):
        problems.append(
            "rules.lessons must be a list of texts, each on one line and at most "
            f"{MOST_LETTERS} characters"
        )
    elif len(lessons) > MOST_LESSONS:
        problems.append(
            f"rules.lessons has {len(lessons)} lessons, and {MOST_LESSONS} is the "
            "most. Take out the least useful ones"
        )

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
    )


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
