"""Reads GitHub's list of pull requests from a file, and keeps the factory's own."""

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from software_factory import queue
from software_factory.errors import FactoryError
from software_factory.projects import FILENAME, Project

PREFIX = "claude/factory-"
# Years far outside these would overflow when a time changes zone or week.
YEARS = range(2008, 3000)
NOT_A_PULL = "it isn't from GitHub's list of pull requests (not the list of issues)"


class PullsError(FactoryError):
    """The file of pull requests can't be used."""


@dataclass(frozen=True)
class Pull:
    is_open: bool
    merged_at: datetime | None


def load(path: Path) -> list[Pull]:
    """The pull requests from the factory's own branches, each number once."""
    items = _read(path)
    if not isinstance(items, list):
        raise PullsError(f"{path}: it must be one list of pull requests")
    return _factorys(items, str(path))


def load_all(path: Path, listed: list[Project]) -> dict[str, list[Pull]]:
    """The factory's pull requests by the project's name in lower case.

    The file has an object with a list for each project, by its name. A project that
    is missing there is missing in the result too, because nothing is known about it.
    """
    lists = _read(path)
    if not isinstance(lists, dict):
        raise PullsError(f"{path}: it must be an object with a list for each project")
    known = {project.name.lower() for project in listed}
    found = {}
    for name, items in lists.items():
        key = name.lower()  # GitHub ignores case in names.
        if key not in known:
            raise PullsError(f"{path}: {name!r} is not in {FILENAME}")
        if key in found:
            raise PullsError(f"{path}: {name!r} is given twice")
        if not isinstance(items, list):
            raise PullsError(f"{path}: the value of {name!r} must be a list")
        found[key] = _factorys(items, f"{path}, {name}")
    return found


def _factorys(items: list, where: str) -> list[Pull]:
    """The factory's own pull requests in one list. An error says where it is."""
    latest = {}
    for position, item in enumerate(items, 1):
        wrong = _problem(item)
        if wrong:
            raise PullsError(f"{where}, item {position}: {wrong}")
        # Filter only after resolving overlapping pages. A later record can
        # lose its head repository and supersede a previously eligible pull.
        latest[item["number"]] = item
    return [
        Pull(item["state"] == "open", _merged_at(item))
        for item in latest.values()
        if (queue.branch_of(item) or "").startswith(PREFIX)
    ]


def _read(path: Path) -> object:
    def unique(pairs):
        fields = dict(pairs)
        if len(fields) != len(pairs):
            raise PullsError(f"{path}: duplicate JSON field")
        return fields

    try:
        return json.loads(path.read_bytes().decode("utf-8"), object_pairs_hook=unique)
    except OSError as error:
        raise PullsError(f"can't read {path}: {error.strerror}") from None
    except (ValueError, RecursionError):
        raise PullsError(f"{path}: not valid JSON in UTF-8") from None


def _problem(item) -> str | None:
    """What is wrong with one item of the list, or None."""
    if not isinstance(item, dict) or "head" not in item or "base" not in item:
        return NOT_A_PULL
    if not _is_whole(item.get("number")) or item["number"] < 1:
        return "number must be a whole number, 1 or more"
    if item.get("state") not in ("open", "closed"):
        return "state must be open or closed"
    return _merged_problem(item) or _branch_problem(item["head"], item["base"])


def _merged_problem(item: dict) -> str | None:
    if "merged_at" not in item:
        return "merged_at is missing"
    if item["merged_at"] is None:
        return None
    if item["state"] == "open":
        return "it is open, so merged_at must be null"
    try:
        merged = _merged_at(item)
    except (TypeError, ValueError):
        merged = None
    if merged is None or merged.tzinfo is None or merged.year not in YEARS:
        return (
            "merged_at must be null or a time with a time zone, "
            f"in the years {YEARS[0]} to {YEARS[-1]}"
        )
    return None


def _merged_at(item: dict) -> datetime | None:
    text = item["merged_at"]
    return None if text is None else datetime.fromisoformat(text)


def _branch_problem(head, base) -> str | None:
    if not isinstance(head, dict) or not isinstance(head.get("ref"), str):
        return "head.ref must be text"
    if "repo" not in head or not (head["repo"] is None or _has_id(head["repo"])):
        return "head.repo must be null or have a whole number as id"
    if not isinstance(base, dict) or not _has_id(base.get("repo")):
        return "base.repo.id must be a whole number"
    return None


def _has_id(repo) -> bool:
    return isinstance(repo, dict) and _is_whole(repo.get("id"))


def _is_whole(value) -> bool:
    # In Python, True counts as an int, so rule it out by type.
    return type(value) is int
