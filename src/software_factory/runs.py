"""Starts and records runs, always through the run log."""

import secrets
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from software_factory import projects, queue, runlog, schedule, settings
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

    def choose(entries, run, now, hours):
        return None, queue.pick(
            items, entries, run, now, hours, ignore_schedule, beside
        )

    run, (_, picked) = _claim(root, choose, run, ignore_schedule, beside is None)
    return run, picked


def claim_in_projects(
    root: Path,
    lists: dict[str, list[dict]],
    run: str | None,
    ignore_schedule: bool,
    beside: tuple[str, int] | None = None,
) -> tuple[str, str, Pick]:
    """Claim the next task of all projects. Also gives the project's name.

    With beside, a project and a task in it, the second task is of that project.
    """
    listed = projects.load(root)
    if listed is None:
        raise settings.SettingsError([f"no {projects.FILENAME} in {root}"])

    def choose(entries, run, now, hours):
        found, picked = queue.pick_project(
            lists, listed, entries, run, now, hours, ignore_schedule, beside
        )
        return projects.log_name(root, found.name), picked

    run, (name, picked) = _claim(root, choose, run, ignore_schedule, beside is None)
    home = next(project.name for project in listed if project.home)
    return run, name or home, picked


def _claim(
    root: Path, choose: Callable, run: str | None, ignore_schedule: bool, ends: bool
) -> tuple[str, tuple[str | None, Pick]]:
    now = datetime.now(UTC)
    run = run or f"{now:%Y%m%d-%H%M}-{secrets.token_hex(2)}"
    # Even then the file matters, because it sets the time zone for a pause.
    if ignore_schedule and not (root / schedule.FILENAME).exists():
        hours = None
    else:
        hours = schedule.load(root)
    chosen = None

    def start(entries):
        nonlocal chosen
        chosen = choose(entries, run, now, hours)
        name, picked = chosen
        return Entry(now, run, runlog.START, picked.task, name)

    try:
        runlog.append(root, start)
    except Stop:
        if ends:
            _end(root, run, now)
        raise
    return run, chosen


def record(
    root: Path,
    run: str,
    number: int,
    event: str,
    project: str | None = None,
    why: tuple[str, ...] = (),
    model: str | None = None,
    specialists: tuple[str, ...] = (),
) -> None:
    name = projects.log_name(root, project)

    def entry(entries):
        queue.check_owner(entries, run, number, name)
        if event in (runlog.BUILD, "check", "review"):
            queue.check_rounds(entries, number, name)
        now = datetime.now(UTC)
        return Entry(now, run, event, number, name, why, model, specialists)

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
