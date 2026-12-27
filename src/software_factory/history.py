"""Shows what happened to one task, from the entries in the run log."""

from datetime import tzinfo
from itertools import groupby

from software_factory.errors import FactoryError
from software_factory.runlog import Entry


class NoHistory(FactoryError):
    """The run log has no entry for the task."""


def text(entries: list[Entry], number: int, timezone: tzinfo) -> str:
    """The task's steps in log order, with a blank line where the run changes."""
    steps = [entry for entry in entries if entry.task == number]
    if not steps:
        raise NoHistory(f"the run log has nothing about task {number}")
    parts = [f"Times are in {timezone}."]
    for _, group in groupby(steps, key=lambda entry: entry.run):
        parts.append("\n".join(_line(entry, timezone) for entry in group))
    return "\n\n".join(parts)


def _line(entry: Entry, timezone: tzinfo) -> str:
    at = entry.at.astimezone(timezone)
    reasons = "".join(f"\n    {why}" for why in entry.why)
    who = ", ".join(filter(None, (entry.model, *entry.specialists)))
    who = f" ({who})" if who else ""
    return f"{at:%Y-%m-%d %H:%M}  {entry.run}  {entry.event}{who}{reasons}"
