"""Compares the packages in a project's pyproject.toml with the newest on PyPI."""

import json
import math
import re
import tomllib
import urllib.error
import urllib.request
from dataclasses import dataclass, field, replace
from http.client import HTTPException
from pathlib import Path

from software_factory.errors import FactoryError

FILENAME = "pyproject.toml"
PYPI = "https://pypi.org/pypi"
SECONDS = 10  # How long PyPI may stay silent.
UNREADABLE = "PyPI gave an answer that can't be read"

# A package's name, its extras, and then its range or address.
ENTRY = re.compile(
    r"\s*([a-z0-9](?:[a-z0-9._-]*[a-z0-9])?)[ \t]*(?:\[[\w\s,.-]*\])?[ \t]*(.*)",
    re.IGNORECASE | re.ASCII,
)
CLAUSE = re.compile(r"[ \t]*(===|[~=!<>]=|<|>)[ \t]*([\w.!+*-]+)[ \t]*", re.ASCII)

# Versions as described on packaging.python.org, with every allowed spelling.
VERSION = re.compile(
    r"""v?(?:(?P<epoch>\d+)!)?(?P<release>\d+(?:\.\d+)*)
    (?:[-_.]?(?P<stage>alpha|a|beta|b|preview|pre|rc|c)[-_.]?(?P<stage_number>\d*))?
    (?P<post>-(?P<short_post>\d+)|[-_.]?(?:post|rev|r)[-_.]?(?P<post_number>\d*))?
    (?P<dev>[-_.]?dev[-_.]?(?P<dev_number>\d*))?
    (?:\+(?P<local>[a-z0-9]+(?:[-_.][a-z0-9]+)*))?""",
    re.IGNORECASE | re.ASCII | re.VERBOSE,
)
STAGES = {"a": 1, "b": 2, "r": 3, "c": 3, "p": 3}  # By first letter: pre means rc.
ONLY_DEV, FINAL = (0, 0), (4, 0)  # Before and after every numbered stage.


class OutdatedError(FactoryError):
    """The project's packages can't be read. Says why."""


class NotChecked(Exception):
    """One package can't be compared. Says why."""


@dataclass(frozen=True, order=True)
class Version:
    """The fields are in the order that decides which version is newer."""

    epoch: int
    numbers: tuple[int, ...]  # Without zeros at the end, so that 1.0 equals 1.
    stage: tuple[int, int]
    post: int  # -1 if it isn't a post release.
    dev: float  # Infinite if it isn't a dev release.
    local: tuple[tuple[int, int, str], ...]
    release: tuple[int, ...] = field(compare=False)  # The numbers as written.

    @property
    def is_test(self) -> bool:
        return self.stage != FINAL or self.dev != math.inf

    def starts_with(self, prefix: "Version") -> bool:
        length = len(prefix.release)
        padded = self.release + (0,) * length
        return self.epoch == prefix.epoch and padded[:length] == prefix.release


@dataclass(frozen=True)
class Package:
    name: str
    group: str | None
    range: str

    def line(self, newest: str) -> str:
        group = f" ({self.group})" if self.group else ""
        verdict = "allowed" if allows(self.range, newest) else "not allowed"
        wanted = self.range or "any version"
        return f"{self.name}{group}: {wanted}, newest {newest}, {verdict}"


def check(root: Path) -> tuple[list[str], list[str]]:
    """A line for each package, and a problem for each that can't be checked."""
    data = _load(root)
    lines, problems = _dynamic(data), []
    entries = _entries(data)
    if not entries and not lines:
        lines.append(f"no packages in {FILENAME}")
    answers: dict[str, str | NotChecked] = {}
    for position, group, entry in entries:
        try:
            package = _package(entry, group, position)
            name = normal(package.name)
            if name not in answers:
                answers[name] = _ask(name)
            if isinstance(answers[name], NotChecked):
                raise NotChecked(f"{package.name}: {answers[name]}")
            lines.append(package.line(answers[name]))
        except NotChecked as error:
            problems.append(str(error))
    return lines, list(dict.fromkeys(problems))


def allows(range: str, version: str) -> bool:
    """Whether a range such as >=1,<2 has room for a version."""
    return all(_fits(*clause, version) for clause in _clauses(range))


def parse(text: str) -> Version:
    """Read a version, or raise ValueError."""
    found = VERSION.fullmatch(text)
    if not found:
        raise ValueError(f"not a version: {text}")
    release = tuple(int(number) for number in found["release"].split("."))
    numbers = release
    while numbers and numbers[-1] == 0:
        numbers = numbers[:-1]
    if found["stage"]:
        letter = found["stage"][0].lower()
        stage = (STAGES[letter], int(found["stage_number"] or 0))
    else:
        stage = ONLY_DEV if found["dev"] and not found["post"] else FINAL
    post = int(found["short_post"] or found["post_number"] or 0)
    return Version(
        epoch=int(found["epoch"] or 0),
        numbers=numbers,
        stage=stage,
        post=post if found["post"] else -1,
        dev=int(found["dev_number"] or 0) if found["dev"] else math.inf,
        local=_local(found["local"]),
        release=release,
    )


def _local(text: str | None) -> tuple[tuple[int, int, str], ...]:
    """The part after a +, where numbers are newer than words."""
    parts = re.split(r"[-_.]", text.lower()) if text else []
    return tuple((1, int(p), "") if p.isdigit() else (0, 0, p) for p in parts)


def _clauses(range: str) -> list[tuple[str, Version | str]]:
    """Split a range into operators and versions, or raise ValueError.

    ==* and !=* stand for a comparison with the start of a version.
    """
    clauses = []
    for part in range.removesuffix(",").split(",") if range else []:
        found = CLAUSE.fullmatch(part)
        if not found:
            raise ValueError(f"not a range: {part}")
        clauses += _clause(*found.groups())
    return clauses


def _clause(operator: str, text: str) -> list[tuple[str, Version | str]]:
    if operator == "===":
        return [(operator, text)]
    is_prefix = operator in ("==", "!=") and text.endswith(".*")
    limit = parse(text.removesuffix(".*") if is_prefix else text)
    if is_prefix:
        if limit.is_test or limit.post >= 0 or limit.local:
            raise ValueError(f"not the start of a version: {text}")
        return [(f"{operator}*", limit)]
    if limit.local and operator not in ("==", "!="):
        raise ValueError(f"{operator} can't be used with {text}")
    if operator != "~=":
        return [(operator, limit)]
    if len(limit.release) < 2:
        raise ValueError(f"~= needs two numbers: {text}")
    return [(">=", limit), ("==*", replace(limit, release=limit.release[:-1]))]


def _fits(operator: str, limit: Version | str, text: str) -> bool:
    if operator == "===":
        return text.lower() == limit.lower()
    version = parse(text)
    if not limit.local:
        version = replace(version, local=())
    match operator:
        case "==":
            return version == limit
        case "!=":
            return version != limit
        case "==*":
            return version.starts_with(limit)
        case "!=*":
            return not version.starts_with(limit)
        case ">=":
            return version >= limit
        case "<=":
            return version <= limit
        case "<":
            # <2 leaves out the test versions of 2 as well.
            if not limit.is_test:
                stage = limit.stage if limit.post >= 0 else ONLY_DEV
                limit = replace(limit, stage=stage, dev=0)
            return version < limit
        case _:
            # >1.7 leaves out 1.7.post1, which is the same release, repackaged.
            original = replace(version, post=-1, dev=math.inf)
            return version > limit and (limit.post >= 0 or original != limit)


def _load(root: Path) -> dict:
    try:
        return tomllib.loads((root / FILENAME).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise OutdatedError(f"no {FILENAME} in {root}") from None
    except OSError as error:
        reason = error.strerror
        raise OutdatedError(f"can't read {root / FILENAME}: {reason}") from None
    except ValueError as error:
        raise OutdatedError(f"{FILENAME} is not valid TOML: {error}") from None


def _table(data: dict, key: str, label: str) -> dict:
    value = data.get(key, {})
    if not isinstance(value, dict):
        raise OutdatedError(f"{label} in {FILENAME} must be a table")
    return value


def _list(value: object, label: str) -> list:
    if not isinstance(value, list):
        raise OutdatedError(f"{label} in {FILENAME} must be a list")
    return value


def _dynamic(data: dict) -> list[str]:
    """Say which packages are missing here because another file lists them."""
    project = _table(data, "project", "project")
    dynamic = _list(project.get("dynamic", []), "project.dynamic")
    return [
        f"{key}: listed outside {FILENAME}, so not checked"
        for key in ("dependencies", "optional-dependencies")
        if key in dynamic
    ]


def _entries(data: dict) -> list[tuple[int, str | None, str]]:
    """Each package's place in its list, its group and its text."""
    project = _table(data, "project", "project")
    label = "project.optional-dependencies"
    optional = _table(project, "optional-dependencies", label)
    groups = _table(data, "dependency-groups", "dependency-groups")
    lists = [("project.dependencies", None, project.get("dependencies", []))]
    lists += [(f"{label}.{key}", key, value) for key, value in optional.items()]
    for key, value in groups.items():
        label = f"dependency-groups.{key}"
        # A group can include another one, which has its own turn.
        kept = [
            item
            for item in _list(value, label)
            if not (isinstance(item, dict) and "include-group" in item)
        ]
        lists.append((label, key, kept))

    entries = []
    for label, group, items in lists:
        for position, item in enumerate(_list(items, label), 1):
            if not isinstance(item, str):
                raise OutdatedError(f"{label} in {FILENAME} must only hold text")
            entries.append((position, group, item))
    own = normal(str(project.get("name", "")))
    return [entry for entry in entries if not _is_named(entry[2], own)]


def _is_named(entry: str, name: str) -> bool:
    found = ENTRY.fullmatch(entry)
    return found is not None and normal(found[1]) == name


def _package(entry: str, group: str | None, position: int) -> Package:
    """Read an entry. Its text isn't repeated, as an address can hold a password."""
    found = ENTRY.fullmatch(entry)
    if not found:
        where = f"group {group}" if group else "the dependencies"
        raise NotChecked(f"package {position} in {where}: can't be read")
    name, rest = found.groups()
    if rest.startswith("@"):
        raise NotChecked(f"{name}: comes from an address, not from PyPI")
    range = rest.partition(";")[0].strip()
    if range.startswith("(") and range.endswith(")"):
        range = range[1:-1].strip()
    try:
        _clauses(range)
    except ValueError:
        raise NotChecked(f"{name}: its version range can't be read") from None
    return Package(name, group, range)


def normal(name: str) -> str:
    """The spelling PyPI uses: My_App and my.app are both my-app."""
    return re.sub(r"[-_.]+", "-", name).lower()


def _ask(name: str) -> str | NotChecked:
    """The newest release, or why there is none, to be reused for each group."""
    try:
        return newest(name)
    except NotChecked as error:
        return error


def ask(path: str, unknown: str = "this package") -> dict:
    """What PyPI's JSON data says at a path, such as flask or flask/2.0."""
    url = f"{PYPI}/{path}/json"
    try:
        with urllib.request.urlopen(url, timeout=SECONDS) as answer:
            data = json.loads(answer.read())
    except urllib.error.HTTPError as error:
        if error.code == 404:
            raise NotChecked(f"PyPI does not know {unknown}") from None
        raise NotChecked(f"PyPI answered with error {error.code}") from None
    except (OSError, HTTPException):
        raise NotChecked("PyPI could not be reached") from None
    except ValueError:
        raise NotChecked(UNREADABLE) from None
    if not isinstance(data, dict):
        raise NotChecked(UNREADABLE)
    return data


def newest(name: str) -> str:
    """The newest release on PyPI that is finished and not withdrawn."""
    data = ask(name)
    try:
        releases = data["releases"]
        usable = [text for text, files in releases.items() if _is_usable(text, files)]
    except (AttributeError, KeyError, TypeError, ValueError):
        raise NotChecked(UNREADABLE) from None
    if not usable:
        raise NotChecked("PyPI has no finished release of this package")
    return max(usable, key=parse)


def _is_usable(text: str, files: list[dict]) -> bool:
    try:
        version = parse(text)
    except ValueError:
        return False  # Some very old releases have names that aren't versions.
    return not version.is_test and any(not file.get("yanked") for file in files)
