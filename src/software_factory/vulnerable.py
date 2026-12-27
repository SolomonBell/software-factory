"""Finds known security problems in the packages that pip freeze lists, using PyPI.

Only names and versions are sent there. pip freeze leaves out pip itself without --all.
"""

import re
from dataclasses import dataclass
from urllib.parse import quote

from software_factory import outdated

NAME = r"[a-z0-9](?:[a-z0-9._-]*[a-z0-9])?"
PINNED = re.compile(rf"({NAME})==([^=\s]+)", re.IGNORECASE | re.ASCII)
# Where a line with an address may still give the package's name.
NAMED = (
    re.compile(rf"^({NAME}) @ ", re.IGNORECASE | re.ASCII),
    re.compile(rf"#egg=({NAME})", re.IGNORECASE | re.ASCII),
)


@dataclass(frozen=True)
class Problem:
    """One entry of PyPI's list of vulnerabilities."""

    id: str
    aliases: list[str]
    fixed_in: list[str]
    withdrawn: bool


def check(text: str) -> tuple[list[str], list[str]]:
    """The lines to show, and what is wrong or could not be checked."""
    pins, problems = _read(text)
    if not pins and not problems:
        return [], ["no packages given, so nothing was checked"]
    lines, affected = [], 0
    for (_, version), name in pins.items():
        try:
            found = _look_up(name, version)
        except outdated.NotChecked as error:
            problems.append(f"{name} {version}: not checked, because {error}")
            continue
        affected += bool(found)
        lines += [f"{name} {version}: {problem}" for problem in found]
    if lines:
        problems.append(
            f"found {_count(len(lines), 'known security problem')}"
            f" in {_count(affected, 'package')}"
        )
    if not problems:
        lines = [f"no known security problems in {_count(len(pins), 'package')}"]
    return lines, problems


def _count(number: int, thing: str) -> str:
    return f"{number} {thing}" if number == 1 else f"{number} {thing}s"


def _read(text: str) -> tuple[dict[tuple[str, str], str], list[str]]:
    """Each different package and version, and a problem for each unreadable line.

    A package is mapped from its PyPI spelling to the spelling first given.
    """
    pins, problems = {}, []
    for number, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        pin = _pin(line)
        if pin:
            name, version = pin
            pins.setdefault((outdated.normal(name), version), name)
        else:
            reason = "not checked, because it isn't name==version"
            problems.append(f"line {number}: {_label(line)}: {reason}")
    return pins, problems


def _pin(line: str) -> tuple[str, str] | None:
    found = PINNED.fullmatch(line)
    if not found:
        return None
    try:
        outdated.parse(found[2])
    except ValueError:
        return None
    return found[1], found[2]


def _label(line: str) -> str:
    """What to call a line. An address isn't repeated, as it can hold a password."""
    if "://" not in line:
        return line
    for pattern in NAMED:
        found = pattern.search(line)
        if found:
            return found[1]
    return "an address"


def _look_up(name: str, version: str) -> list[str]:
    """Each known problem of one version, as text."""
    path = f"{outdated.normal(name)}/{quote(version, safe='')}"
    data = outdated.ask(path, "this version")
    entries = data.get("vulnerabilities")
    if not isinstance(entries, list):
        raise outdated.NotChecked(outdated.UNREADABLE)
    problems = [_problem(entry) for entry in entries]
    standing = [problem for problem in problems if not problem.withdrawn]
    return [_describe(same) for same in _merge(standing)]


def _problem(entry: object) -> Problem:
    """Read an entry. Anything unexpected must not pass for no problem."""
    if not isinstance(entry, dict) or not isinstance(entry.get("id"), str):
        raise outdated.NotChecked(outdated.UNREADABLE)
    return Problem(
        id=entry["id"],
        aliases=_texts(entry.get("aliases")),
        fixed_in=_texts(entry.get("fixed_in")),
        withdrawn=bool(entry.get("withdrawn")),
    )


def _texts(value: object) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise outdated.NotChecked(outdated.UNREADABLE)
    return value


def _merge(problems: list[Problem]) -> list[list[Problem]]:
    """Group the entries that share an id or alias, also through a third entry."""
    groups: list[tuple[set[str], list[int]]] = []
    for position, problem in enumerate(problems):
        names, positions = {problem.id, *problem.aliases}, [position]
        apart = []
        for other_names, other_positions in groups:
            if names & other_names:
                names |= other_names
                positions += other_positions
            else:
                apart.append((other_names, other_positions))
        groups = [*apart, (names, sorted(positions))]
    in_order = sorted(positions for _, positions in groups)
    return [[problems[position] for position in group] for group in in_order]


def _describe(same: list[Problem]) -> str:
    """One problem, given every entry PyPI has for it."""
    first = same[0].id
    names = [name for problem in same for name in (problem.id, *problem.aliases)]
    cves = list(dict.fromkeys(n for n in names if n.startswith("CVE-")))
    also = f" ({', '.join(cves)})" if cves not in ([], [first]) else ""
    fixes = list(dict.fromkeys(v for problem in same for v in problem.fixed_in))
    fixed = f"fixed in {', '.join(fixes)}" if fixes else "no fixed version listed"
    return f"{first}{also}, {fixed}"
