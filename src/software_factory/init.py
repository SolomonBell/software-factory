"""Writes a starter factory.toml for a new project."""

import json
from pathlib import Path

from software_factory import settings


def create(
    root: Path, test: str, name: str | None = None, setup: str | None = None
) -> settings.Settings:
    """Write the file, but only if it would load and none exists yet."""
    content = render(root, test, name, setup)
    path = root / settings.FILENAME
    try:
        # Mode x never overwrites, even if the file appeared a moment ago.
        with path.open("xb") as file:
            file.write(content)
    except FileExistsError:
        problem = f"{path} already exists, so it was left unchanged"
        raise settings.SettingsError([problem]) from None
    except FileNotFoundError:
        raise settings.SettingsError([f"no folder at {root}"]) from None
    except OSError as error:
        problem = f"can't write {path}: {error.strerror}"
        raise settings.SettingsError([problem]) from None
    return settings.loads(content.decode("utf-8"))


def render(
    root: Path, test: str, name: str | None = None, setup: str | None = None
) -> bytes:
    """What the file for this project contains, but only if it would load."""
    text = _render(root.resolve().name if name is None else name, test, setup)
    settings.loads(text)
    try:
        return text.encode("utf-8")
    except UnicodeEncodeError:
        problem = "the name or test command has characters that UTF-8 can't store"
        raise settings.SettingsError([problem]) from None


def _render(name: str, test: str, setup: str | None) -> str:
    if setup is None:
        setup_lines = """\
# Optional: installs what the project needs. Remove the # to use it.
# setup = "npm ci\""""
    else:
        setup_lines = f"""\
# Installs what the project needs.
setup = {_quote(setup)}"""
    return f"""\
# Tells the software factory how to work on this project.

[project]
# What the factory calls this project.
name = {_quote(name)}
# Projects with lower numbers go first.
priority = 100

[commands]
{setup_lines}
# Runs the tests. It must fail when a test fails.
test = {_quote(test)}

[rules]
# Files that agents must not change. ** matches any folders and files.
# The agents' instructions are in .claude/, and schedule.toml says when they may work.
protected_paths = [
    "factory.toml",
    "schedule.toml",
    ".github/**",
    ".claude/**",
    "**/CLAUDE.md",
    "**/.mcp.json",
]
# How code should be written here, in plain words.
style = ""
# What the builder should learn from its mistakes here. /learn-lessons suggests these.
lessons = []
"""


def _quote(value: str) -> str:
    """Quote text for TOML, which reads JSON strings with two exceptions."""
    # TOML rejects JSON's escapes for emoji, and a raw delete character.
    return json.dumps(value, ensure_ascii=False).replace("\x7f", "\\u007f")
