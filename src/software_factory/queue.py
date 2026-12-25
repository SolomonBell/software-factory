"""Picks the next task, and lets only one run work at a time."""

import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from software_factory import runlog, task
from software_factory.runlog import Entry
from software_factory.schedule import Schedule

PAUSE = "pause"  # The label on an issue that pauses the factory.
IDEA = "idea"  # The label on an issue that describes a whole small app.
UNDO = "claude/factory-undo-"  # The start of a branch that undoes a change.

# A run that hits the usage limit can't say so. It counts as over once it has
# been silent for longer than any one step should take.
SILENCE = timedelta(hours=2)

# A task that keeps getting cut off could otherwise use up every night.
MAX_ATTEMPTS = 5


# The last place on Earth where a date begins. Without a schedule to name a time
# zone, a pause lasts until its end date has begun there too.
LAST_ZONE = timezone(timedelta(hours=-12))


class Stop(Exception):
    """There is nothing this run may do now. Says why."""


@dataclass(frozen=True)
class Pick:
    task: int
    last_step: str | None  # The last step an earlier run recorded, if any.


def pick(
    items: list[dict],
    entries: list[Entry],
    run: str,
    now: datetime,
    schedule: Schedule | None,
    ignore_schedule: bool = False,
    beside: int | None = None,
) -> Pick:
    """Choose a task from GitHub's lists of open issues and pull requests.

    ignore_schedule skips the hours and the nightly limit, but not a pause.
    beside is the task this run is working on, to choose a second one next to it.
    """
    if not schedule and not ignore_schedule:
        raise Stop("no schedule is set")
    issues = [item for item in items if "head" not in item]
    in_review = {_branch(item) for item in items if "head" in item}
    _check_pause(issues, now, schedule)
    _check_undo(in_review)
    _check_other_runs(entries, run, now)
    night = None if ignore_schedule else _check_hours(now, schedule)

    if beside is not None:
        _check_beside(issues, entries, run, beside, schedule)
        # An app has steps that build on each other, so it is built alone.
        issues = [i for i in issues if i["number"] != beside and not _is_idea(i)]

    waiting, too_many = [], []
    for number in _ready(issues):
        history = _since_last_result(entries, number)
        if history is None or f"claude/factory-{number}" in in_review:
            continue
        attempts = sum(entry.event == runlog.START for entry in history)
        (too_many if attempts >= MAX_ATTEMPTS else waiting).append((number, history))

    if not waiting:
        message = "no task is ready"
        if too_many:
            numbers = ", ".join(str(number) for number, _ in too_many)
            message += f" (cut off {MAX_ATTEMPTS} times: {numbers})"
        raise Stop(message)

    # Unfinished work comes first, then the oldest issue.
    number, history = min(waiting, key=lambda item: (not item[1], item[0]))
    if not ignore_schedule:
        _check_limit(entries, number, night, now, schedule)
    steps = [entry.event for entry in history if entry.event in runlog.STEPS]
    return Pick(number, steps[-1] if steps else None)


def _branch(pull: dict) -> str | None:
    """The branch of a pull request, unless it comes from someone's copy."""
    head, base = pull["head"], pull["base"]
    is_ours = head["repo"] and head["repo"]["id"] == base["repo"]["id"]
    return head["ref"] if is_ours else None


def check_owner(entries: list[Entry], run: str, number: int) -> None:
    """Stop a run that another run has replaced."""
    starts = [entry for entry in entries if entry.event == runlog.START]
    replaced = not starts or starts[-1].run != run
    if replaced or number not in _started_by(entries, run):
        raise Stop(f"run {run} is not working on task {number} any more")


def _started_by(entries: list[Entry], run: str) -> set[int]:
    """The tasks that this run was the last one to start."""
    last = {e.task: e.run for e in entries if e.event == runlog.START}
    return {number for number, starter in last.items() if starter == run}


def _check_beside(
    issues: list[dict],
    entries: list[Entry],
    run: str,
    number: int,
    schedule: Schedule | None,
) -> None:
    """Stop unless this run may start a second task next to this one."""
    if schedule is None or schedule.tasks_at_once < 2:
        raise Stop("schedule.toml allows one task at a time")
    check_owner(entries, run, number)
    unfinished = {
        task for task in _started_by(entries, run) if _since_last_result(entries, task)
    }
    if number not in unfinished:
        raise Stop(f"run {run} has finished task {number}, so nothing is beside it")
    if unfinished != {number}:
        raise Stop(f"run {run} is already working on two tasks")
    if any(issue["number"] == number and _is_idea(issue) for issue in issues):
        raise Stop(f"task {number} is an idea for an app, which is built alone")


def _is_idea(issue: dict) -> bool:
    return any(label["name"] == IDEA for label in issue["labels"])


def _check_pause(issues: list[dict], now: datetime, schedule: Schedule | None) -> None:
    today = now.astimezone(schedule.timezone if schedule else LAST_ZONE).date()
    for issue in issues:
        labels = {label["name"] for label in issue["labels"]}
        if PAUSE not in labels or issue["author_association"] != "OWNER":
            continue
        until = _pause_end(issue["body"] or "")
        if until is None or today < until:
            when = f"until {until}" if until else "until that issue is closed"
            raise Stop(f"paused by issue {issue['number']} {when}")


def _check_undo(branches: set[str | None]) -> None:
    """Build nothing on a main branch that is known to be broken."""
    numbers = [b.removeprefix(UNDO) for b in branches if b and b.startswith(UNDO)]
    if numbers:
        changes = ", ".join(sorted(numbers))
        raise Stop(f"main is broken until the undo of {changes} is merged or closed")


def _pause_end(body: str) -> date | None:
    """The date in the pause form. If it can't be read, stay paused."""
    found = re.search(r"^### Start again on\s+(\d{4}-\d\d-\d\d)\s*$", body, re.M)
    try:
        return date.fromisoformat(found[1]) if found else None
    except ValueError:
        return None


def _check_other_runs(entries: list[Entry], run: str, now: datetime) -> None:
    if not entries:
        return
    last = entries[-1]
    is_over = last.event == runlog.STOP or now - last.at >= SILENCE
    if last.run != run and not is_over:
        raise Stop(f"run {last.run} is still working")


def _check_hours(now: datetime, schedule: Schedule) -> datetime:
    night = schedule.night_start(now)
    if night is None:
        hours = f"{schedule.start:%H:%M} to {schedule.end:%H:%M}"
        raise Stop(f"outside working hours ({hours} {schedule.timezone})")
    return night


def _check_limit(
    entries: list[Entry],
    number: int,
    night: datetime,
    now: datetime,
    schedule: Schedule,
) -> None:
    limit = schedule.task_limit(now)
    started = {e.task for e in entries if e.event == runlog.START and e.at >= night}
    if limit is not None and number not in started and len(started) >= limit:
        raise Stop(f"tonight's limit of {limit} tasks is reached")


def _ready(issues: list[dict]) -> list[int]:
    numbers = []
    for issue in issues:
        try:
            numbers.append(task.from_issue(issue).number)
        except task.NotReady:
            continue
    return numbers


def _since_last_result(entries: list[Entry], number: int) -> list[Entry] | None:
    """The unfinished work on a task. None if its pull request is waiting."""
    history: list[Entry] = []
    for entry in entries:
        if entry.task != number:
            continue
        history.append(entry)
        if entry.event in runlog.RESULTS:
            history = []
    last = next((e for e in reversed(entries) if e.task == number), None)
    return None if last and last.event == "pull-request" else history
