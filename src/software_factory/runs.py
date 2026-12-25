"""Starts and records runs, always through the run log."""

import secrets
from datetime import UTC, datetime
from pathlib import Path

from software_factory import queue, runlog, schedule
from software_factory.queue import Pick, Stop
from software_factory.runlog import Entry


def claim(
    root: Path,
    items: list[dict],
    run: str | None,
    ignore_schedule: bool,
    beside: int | None = None,
) -> tuple[str, Pick]:
    """Claim the next task. Raises Stop, and ends the run, if there is none.

    With beside, the run is still working on that task, so it doesn't end.
    """
    now = datetime.now(UTC)
    run = run or f"{now:%Y%m%d-%H%M}-{secrets.token_hex(2)}"
    # Even then the file matters, because it sets the time zone for a pause.
    if ignore_schedule and not (root / schedule.FILENAME).exists():
        hours = None
    else:
        hours = schedule.load(root)
    picked = None

    def start(entries):
        nonlocal picked
        picked = queue.pick(items, entries, run, now, hours, ignore_schedule, beside)
        return Entry(now, run, runlog.START, picked.task)

    try:
        runlog.append(root, start)
    except Stop:
        if beside is None:
            _end(root, run, now)
        raise
    return run, picked


def record(root: Path, run: str, number: int, event: str) -> None:
    def entry(entries):
        queue.check_owner(entries, run, number)
        return Entry(datetime.now(UTC), run, event, number)

    runlog.append(root, entry)


def _end(root: Path, run: str, now: datetime) -> None:
    """Let others start, unless another run is already the one working."""

    def stop(entries):
        if not entries or entries[-1].run != run or entries[-1].event == runlog.STOP:
            raise Stop("this run is not the one working")
        return Entry(now, run, runlog.STOP)

    try:
        runlog.append(root, stop)
    except Stop:
        pass
