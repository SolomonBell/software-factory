"""Reads the benchmark's results and gives the score of each run.

It also adds up the builder's first tries for each version of its instructions. Only
dates and counts are given, and the commit of first tries, never how a single task went.
"""

import datetime
import json
import re
import tomllib
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

from software_factory import git
from software_factory.benchmark import FOLDER, BenchmarkError, Task, tasks
from software_factory.improve import HELD_BACK, MODELS, result_counts
from software_factory.improve import RESULTS as FIRST_TRIES

RESULTS = f"{FOLDER}/results.jsonl"


@dataclass(frozen=True)
class Run:
    date: datetime.date  # The day of its last result.
    solved: int
    total: int
    old_tasks: bool = False  # It did another list of tasks than today's.


@dataclass(frozen=True)
class Scores:
    finished: tuple[Run, ...] = ()  # In the order of the file.
    unfinished: int = 0  # Runs that lack the result of some task.
    unclear: int = 0  # Runs that may lack one, but their list of tasks is unknown.


@dataclass(frozen=True)
class Version:
    """One model's first tries with one version of the builder's instructions."""

    commit: str  # As the first of its lines writes it.
    model: str
    date: datetime.date  # The day of its last line in the file.
    solved: int
    total: int


@dataclass
class _Group:
    """The results of one run."""

    expected: set[str] | None  # What a finished run has. None if it isn't known.
    results: dict[str, dict] = field(default_factory=dict)  # By task.

    def is_finished(self, today: set[str]) -> bool:
        expected = today if self.expected is None else self.expected
        return expected <= self.results.keys()


def load(root: Path) -> Scores:
    results = _results(root / RESULTS)
    if not results:
        # Projects without a benchmark have no list of tasks.
        return Scores()
    known = tasks(root).values()
    today = _names(known)
    held_back = sum(task.held_back for task in known)
    runs = _runs(root, results, today)
    left_out = [run for run in runs if not run.is_finished(today)]
    unclear = sum(run.expected is None for run in left_out)
    return Scores(
        tuple(_total(run, today, held_back) for run in runs if run.is_finished(today)),
        len(left_out) - unclear,
        unclear,
    )


def first_tries(root: Path) -> tuple[Version, ...]:
    """One sum for each version and model, in the order in which they first appear.

    If a version had two rounds, each task counts twice.
    """
    results = _results(root / FIRST_TRIES, is_first_try=True)
    aliases = _commit_names({result["commit"] for result in results})
    versions = {}
    for result in results:
        key = aliases[result["commit"]], result["model"]
        versions.setdefault(key, []).append(result)
    return tuple(
        _version(lines[0]["commit"], model, lines)
        for (_, model), lines in versions.items()
    )


def _commit_names(names: set[str]) -> dict[str, str]:
    """Resolve each recorded prefix against all observed versions before grouping."""
    aliases = {}
    for longest in sorted(names, key=len, reverse=True):
        if longest in aliases:
            continue  # Already covered by a longer spelling.
        for size in range(7, len(longest) + 1):
            prefix = longest[:size]
            if prefix not in names:
                continue
            if prefix in aliases:
                raise BenchmarkError(
                    f"{FIRST_TRIES}: ambiguous commit prefix, verify full commit IDs"
                )
            aliases[prefix] = longest
    return aliases


def _version(commit: str, model: str, results: list[dict]) -> Version:
    solved = sum(result["solved"] for result in results)
    total = sum(result["total"] for result in results)
    return Version(commit, model, results[-1]["date"], solved, total)


def _results(path: Path, is_first_try: bool = False) -> list[dict]:
    try:
        lines = path.read_bytes().split(b"\n")
    except FileNotFoundError:
        return []
    except OSError as error:
        raise BenchmarkError(f"can't read {path}: {error.strerror}") from None
    results = []
    for number, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        try:
            results.append(_result(line, is_first_try))
        except (ValueError, RecursionError) as error:
            # The parser's own message could repeat what is on the line.
            known = isinstance(error, _Invalid)
            reason = str(error) if known else "not valid JSON in UTF-8"
            raise BenchmarkError(f"{path}, line {number}: {reason}") from None
    return results


class _Invalid(ValueError):
    """A line is JSON, but not a result. Says why."""


def _unique(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise _Invalid("duplicate JSON field")
    return fields


def _result(line: bytes, is_first_try: bool) -> dict:
    """The date, commit, task, solved and total of one line."""
    found = json.loads(line.decode("utf-8"), object_pairs_hook=_unique)
    if not isinstance(found, dict):
        raise _Invalid("not a JSON object")
    task = found.get("task")
    if not isinstance(task, str):
        raise _Invalid('"task" must be text')
    try:
        solved, total = result_counts(found)
    except ValueError as error:
        raise _Invalid(str(error)) from None
    date = _date(found.get("date"))
    if is_first_try and not _is_commit(found.get("factory")):
        raise _Invalid('"factory" must be a commit')
    if is_first_try and found.get("model") not in MODELS:
        raise _Invalid(f'"model" must be one of {", ".join(MODELS)}')
    return {
        "date": date,
        "commit": found.get("factory"),
        "model": found.get("model"),
        "task": task,
        "solved": int(solved),
        "total": total,
    }


def _is_commit(text: object) -> bool:
    return isinstance(text, str) and bool(re.fullmatch(r"[0-9a-f]{7,64}", text))


def _date(text: object) -> datetime.date:
    if isinstance(text, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", text):
        try:
            return datetime.date.fromisoformat(text)
        except ValueError:
            pass  # Such as month 13.
    raise _Invalid('"date" must be a date such as 2027-01-31')


def _runs(root: Path, results: list[dict], today: set[str]) -> list[_Group]:
    """Sort the results into runs.

    Lines don't name their run. A new one starts when the last one is finished, when a
    task comes again or when the list of tasks changed.
    """
    runs: list[_Group] = []
    expected = None
    for result in results:
        # The commits of a run can be gone after its branch is merged and deleted. Its
        # list is then the one before, because such a branch doesn't change the tasks.
        expected = _expected_at(root, result["commit"]) or expected
        if (
            not runs
            or runs[-1].is_finished(today)
            or result["task"] in runs[-1].results
            # With no manifest, a completed held-back batch from a
            # different suite must not supply today's hidden score.
            or (
                expected is None
                and HELD_BACK in runs[-1].results
                and not runs[-1].results.keys() <= today
                and result["task"] in today
            )
            or runs[-1].expected != expected
        ):
            runs.append(_Group(expected))
        runs[-1].results[result["task"]] = result
    return runs


def _expected_at(root: Path, commit: object) -> set[str] | None:
    """What a finished run had at a commit, or None if that can't be found.

    A copy without the full Git history lacks old commits. The user can get them with
    git fetch --unshallow.
    """
    if not _is_commit(commit):
        return None
    try:
        # The dot makes the path start at root, also inside a bigger repo.
        text = git.run(root, "show", f"{commit}:./{FOLDER}/tasks.toml")
        data = tomllib.loads(text)
        return _names(Task(name, **values) for name, values in data.items())
    except (git.GitError, TypeError, ValueError):
        return None


def _names(found: Iterable[Task]) -> set[str]:
    """The tasks as results name them."""
    return {HELD_BACK if task.held_back else task.name for task in found}


def _total(run: _Group, today: set[str], held_back: int) -> Run:
    results = list(run.results.values())
    solved = sum(result["solved"] for result in results)
    total = sum(result["total"] for result in results)
    # All held-back tasks have one name, so also compare how many there were.
    held = run.results.get(HELD_BACK)
    old_tasks = run.expected not in (None, today) or (
        held is not None and held["total"] != held_back
    )
    return Run(results[-1]["date"], solved, total, old_tasks)
