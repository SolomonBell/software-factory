"""Turns the run log into a table that people can read."""

from collections import defaultdict
from datetime import timedelta

from software_factory import runlog
from software_factory.runlog import Entry

HEADER = [
    "| Task | Result | Working time | Runs | Reviews |",
    "| --- | --- | --- | --- | --- |",
]


def table(entries: list[Entry]) -> str:
    by_task = defaultdict(list)
    for entry in entries:
        if entry.task:
            by_task[entry.task].append(entry)
    if not by_task:
        return "The run log is empty."
    return "\n".join(HEADER + [_row(n, by_task[n]) for n in sorted(by_task)])


def _row(number: int, entries: list[Entry]) -> str:
    result = entries[-1].event
    if result not in runlog.RESULTS:
        result = "unfinished"
    runs = len({entry.run for entry in entries})
    reviews = sum(entry.event == "review" for entry in entries)
    minutes = round(_working_time(entries) / timedelta(minutes=1))
    return f"| #{number} | {result} | {minutes} min | {runs} | {reviews} |"


def _working_time(entries: list[Entry]) -> timedelta:
    """Add up each run by itself, so the wait between two runs doesn't count."""
    times = defaultdict(list)
    for entry in entries:
        times[entry.run].append(entry.at)
    return sum((max(t) - min(t) for t in times.values()), timedelta())
