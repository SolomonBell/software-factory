"""Starts and records runs, always through the run log."""

import os
import re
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

    run, (_, picked) = _claim(
        root, choose, run, ignore_schedule, beside is None, {None: items}
    )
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

    supplied = {key.lower(): value for key, value in lists.items()}
    if len(supplied) != len(lists):
        raise settings.SettingsError(["a project is given twice"])
    home_name = next((p.name.lower() for p in listed if p.home), None)
    if home_name not in supplied:
        # Let pick_project report the unavailable home before any reconciliation.
        supplied = {}
    inputs = {
        None if project.home else project.name: supplied.get(project.name.lower(), [])
        for project in listed
        if not project.paused
    }
    run, (name, picked) = _claim(
        root, choose, run, ignore_schedule, beside is None, inputs
    )
    home = next(project.name for project in listed if project.home)
    return run, name or home, picked


def _published(inputs):
    """Only fresh GitHub evidence of a same-repo, open PR targeting main."""
    for name, items in inputs.items():
        for item in items:
            if "head" not in item or item.get("state") != "open":
                continue
            base = item["base"]
            if base.get("ref") != "main" or item.get("draft") is not False:
                continue
            if name and base["repo"].get("full_name", "").lower() != name.lower():
                continue
            branch = queue.branch_of(item)
            match = re.fullmatch(r"claude/factory-([1-9][0-9]*)", branch or "")
            if match:
                yield name, int(match[1])


def _repair(root, run, inputs):
    """Recover the missing receipt after PR creation, without publishing again."""

    class Skip(Exception):
        pass

    opened = set(_published(inputs))
    if not opened:
        return

    def receipt(entries):
        now = datetime.now(UTC)
        queue._check_other_runs(entries, run, now)
        for name, number in opened:
            here = runlog.of(entries, name)
            history = queue.since_last_result(here, number)
            if not history or history[-1].event != "publish" or history[-1].run == run:
                continue
            if any(e.event == runlog.START for e in history):
                return Entry(now, run, "pull-request", number, name)
        raise Skip

    for _ in range(len(opened)):
        try:
            runlog.append(root, receipt)
        except Skip:
            break


def _claim(
    root: Path,
    choose: Callable,
    run: str | None,
    ignore_schedule: bool,
    ends: bool,
    inputs: dict[str | None, list[dict]],
) -> tuple[str, tuple[str | None, Pick]]:
    now = datetime.now(UTC)
    managed = os.environ.get("FACTORY_SUPERVISED_RUN")
    if managed and (
        not managed.startswith(queue.MANAGED) or run not in (None, managed)
    ):
        raise Stop("the supervisor owns a different run")
    fresh = run is None
    run = managed or run or f"{now:%Y%m%d-%H%M}-{secrets.token_hex(6)}"
    # Even then the file matters, because it sets the time zone for a pause.
    if ignore_schedule and not (root / schedule.FILENAME).exists():
        hours = None
    else:
        hours = schedule.load(root)
    if managed and ignore_schedule:
        raise Stop("supervised runs must follow the schedule")
    chosen = None

    def start(entries):
        nonlocal chosen, now
        now = datetime.now(UTC)
        chosen = choose(entries, run, now, hours)
        name, picked = chosen
        return Entry(now, run, runlog.START, picked.task, name)

    try:
        if fresh:
            _repair(root, run, inputs)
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
        if run.startswith(queue.MANAGED) and queue.expired(
            entries[-1], datetime.now(UTC)
        ):
            raise Stop("the supervised claim has expired")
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
