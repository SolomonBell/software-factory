"""Reads the benchmark's results and gives the score of each run.

Only the date and the counts of a run are given, never how a single task went.
"""

import datetime
import json
import re
from dataclasses import dataclass
from pathlib import Path

from software_factory.benchmark import BenchmarkError, tasks
from software_factory.improve import HELD_BACK, RESULTS


@dataclass(frozen=True)
class Run:
    date: datetime.date  # The day of its last result.
    solved: int
    total: int


@dataclass(frozen=True)
class Scores:
    finished: tuple[Run, ...] = ()  # In the order of the file.
    unfinished: int = 0  # Runs that lack the result of some task.


def load(root: Path) -> Scores:
    runs = _runs(_results(root / RESULTS))
    if not runs:
        # Projects without a benchmark have no list of tasks.
        return Scores()
    expected = _expected(root)
    finished = tuple(_total(run) for run in runs if expected <= run.keys())
    return Scores(finished, len(runs) - len(finished))


def _results(path: Path) -> list[dict]:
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
            results.append(_result(line))
        except (ValueError, RecursionError) as error:
            # The parser's own message could repeat what is on the line.
            known = isinstance(error, _Invalid)
            reason = str(error) if known else "not valid JSON in UTF-8"
            raise BenchmarkError(f"{path}, line {number}: {reason}") from None
    return results


class _Invalid(ValueError):
    """A line is JSON, but not a result. Says why."""


def _result(line: bytes) -> dict:
    """The date, task, solved and total of one line."""
    found = json.loads(line.decode("utf-8"))
    if not isinstance(found, dict):
        raise _Invalid("not a JSON object")
    task = found.get("task")
    if not isinstance(task, str):
        raise _Invalid('"task" must be text')
    if task == HELD_BACK:
        solved, total = found.get("solved"), found.get("total")
        # Not isinstance, because true and false would count as numbers.
        if type(solved) is not int or type(total) is not int:
            raise _Invalid('"solved" and "total" must be whole numbers')
        if not (0 <= solved <= total and total >= 1):
            raise _Invalid('"solved" must be from 0 to "total", which is at least 1')
    else:
        solved, total = found.get("solved"), 1
        if not isinstance(solved, bool):
            raise _Invalid('"solved" must be true or false')
    date = _date(found.get("date"))
    return {"date": date, "task": task, "solved": int(solved), "total": total}


def _date(text: object) -> datetime.date:
    if isinstance(text, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", text):
        try:
            return datetime.date.fromisoformat(text)
        except ValueError:
            pass  # Such as month 13.
    raise _Invalid('"date" must be a date such as 2027-01-31')


def _runs(results: list[dict]) -> list[dict[str, dict]]:
    """The results of each run, by task.

    Lines don't name their run, so a new one starts when a task comes again.
    """
    runs: list[dict[str, dict]] = []
    for result in results:
        if not runs or result["task"] in runs[-1]:
            runs.append({})
        runs[-1][result["task"]] = result
    return runs


def _expected(root: Path) -> set[str]:
    """What a finished run has a result for."""
    return {HELD_BACK if task.held_back else task.name for task in tasks(root).values()}


def _total(run: dict[str, dict]) -> Run:
    results = list(run.values())
    solved = sum(result["solved"] for result in results)
    total = sum(result["total"] for result in results)
    return Run(results[-1]["date"], solved, total)
