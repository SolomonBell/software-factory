"""Picks the next task, and lets only one run work at a time."""

import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from software_factory import projects, runlog, task
from software_factory.errors import FactoryError
from software_factory.projects import Project
from software_factory.runlog import Entry
from software_factory.schedule import Schedule
from software_factory.settings import SettingsError

PAUSE = "pause"  # The label on an issue that pauses the factory.
IDEA = "idea"  # The label on an issue that describes a whole small app.
UNDO = "claude/factory-undo-"  # The start of a branch that undoes a change.

# A run that hits the usage limit can't say so. It counts as over once it has
# been silent for longer than any one step should take.
SILENCE = timedelta(hours=2)
MANAGED = "supervised-"
LEASE = timedelta(minutes=15)


def expired(last: Entry, now: datetime) -> bool:
    """Old coordinators have no watchdog and need the original grace period."""
    limit = LEASE if last.run.startswith(MANAGED) else SILENCE
    return now - last.at >= limit


# A task that keeps getting cut off could otherwise use up every night.
MAX_ATTEMPTS = 5

# So often may a builder repair what the reviewer found, before the owner decides.
MAX_ROUNDS = 2
APPROVED = ("review", "publish")  # What a run records if the reviewer had no wishes.


# The last place on Earth where a date begins. Without a schedule to name a time
# zone, a pause lasts until its end date has begun there too.
LAST_ZONE = timezone(timedelta(hours=-12))


class Stop(FactoryError):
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
    project: str | None = None,
) -> Pick:
    """Choose a task from GitHub's lists of open issues and pull requests.

    ignore_schedule skips the hours and the nightly limit, but not a pause.
    beside is a task this run is working on, to choose another one next to it.
    project is the run log's name for the project that the lists are from.
    """
    if not schedule and not ignore_schedule:
        raise Stop("no schedule is set")
    issues = [item for item in items if "head" not in item]
    in_review = {branch_of(item) for item in items if "head" in item}
    _check_pause(issues, now, schedule)
    _check_undo(in_review)
    _check_other_runs(entries, run, now)
    night = None if ignore_schedule else _check_hours(now, schedule)

    if beside is not None:
        _check_beside(issues, entries, run, beside, schedule, project)
        # An app has steps that build on each other, so it is built alone.
        ours = {number for _, number in _unfinished(entries, run)}
        issues = [i for i in issues if i["number"] not in ours and not _is_idea(i)]

    waiting, too_many = [], []
    entries_here = runlog.of(entries, project)
    for number in ready_numbers(issues):
        history = since_last_result(entries_here, number)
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
        _check_limit(entries, (project, number), night, now, schedule)
    steps = [entry.event for entry in history if entry.event in runlog.STEPS]
    return Pick(number, steps[-1] if steps else None)


def pick_project(
    lists: dict[str, list[dict]],
    listed: list[Project],
    entries: list[Entry],
    run: str,
    now: datetime,
    schedule: Schedule | None,
    ignore_schedule: bool = False,
    beside: tuple[str, int] | None = None,
) -> tuple[Project, Pick]:
    """Choose a task from several projects, given GitHub's lists for each name.

    One run, one schedule and one nightly limit count for all of them together.
    beside is a project and a task in it that this run is working on, to choose
    another one of the same project.
    """
    if len({name.lower() for name in lists}) < len(lists):
        raise SettingsError(["a project is given twice"])
    lists = {name.lower(): items for name, items in lists.items()}
    if unknown := lists.keys() - {project.name.lower() for project in listed}:
        raise SettingsError([f"not in {projects.FILENAME}: {name}" for name in unknown])
    home = next((project for project in listed if project.home), None)
    if home is None:
        raise SettingsError([f"no project in {projects.FILENAME} has home = true"])
    if home.name.lower() not in lists:
        problem = f"the issues of {home.name} are missing, and one may be a pause"
        raise SettingsError([problem])
    # The factory itself is broken or paused, so it works nowhere.
    items = lists[home.name.lower()]
    _check_pause([item for item in items if "head" not in item], now, schedule)
    _check_undo({branch_of(item) for item in items if "head" in item})

    if beside:
        listed = [p for p in listed if p.name.lower() == beside[0].lower()]
        if not listed:
            raise SettingsError([f"not in {projects.FILENAME}: {beside[0]}"])
    found, reasons = [], []
    for project in listed:
        if project.paused:
            continue
        name = None if project.home else project.name
        try:
            if project.name.lower() not in lists:
                raise Stop("its issues could not be read")
            chosen = pick(
                lists[project.name.lower()],
                entries,
                run,
                now,
                schedule,
                ignore_schedule,
                beside[1] if beside else None,
                name,
            )
        except Stop as reason:
            reasons.append((project.name, str(reason)))
            continue
        here = runlog.of(entries, name)
        last = max((entry.at for entry in here if entry.task), default=None)
        is_new = not since_last_result(here, chosen.task)
        # With the same priority, unfinished work comes first, then a project that was
        # never worked on, so None is never compared with a time.
        order = (project.priority, is_new, last is not None, last or 0)
        found.append((order, project, chosen))
    if not found:
        raise Stop(_why_nowhere(reasons))
    _, project, chosen = min(found, key=lambda item: item[0])
    return project, chosen


def _why_nowhere(reasons: list[tuple[str, str]]) -> str:
    if not reasons:
        return f"nothing may start, because {projects.FILENAME} pauses it"
    if len({reason for _, reason in reasons}) == 1:
        return reasons[0][1]
    return "; ".join(f"{name}: {reason}" for name, reason in reasons)


def branch_of(pull: dict) -> str | None:
    """The branch of a pull request, unless it comes from someone's copy."""
    head, base = pull["head"], pull["base"]
    is_ours = head["repo"] and head["repo"]["id"] == base["repo"]["id"]
    return head["ref"] if is_ours else None


def check_owner(
    entries: list[Entry], run: str, number: int, project: str | None = None
) -> None:
    """Only a live claim in the current run may append task events.

    A new claim can reopen a task. Starting another task in the same run
    must not revive an earlier claim after a stop or a takeover.
    """
    wanted = (runlog.key(project), number)
    for event in reversed(entries):
        if event.event == runlog.STOP:
            break
        if event.event == runlog.START and event.run != run:
            break
        if _task_of(event) != wanted:
            continue
        if event.event in runlog.RESULTS:
            raise Stop(f"run {run} has finished task {number}, so claim it anew")
        if event.event == runlog.START:
            return
    raise Stop(f"run {run} is not working on task {number} any more")


def check_rounds(entries: list[Entry], number: int, project: str | None = None) -> None:
    """Refuse more work on something that the reviewer keeps sending back.

    An idea has a review for each step, so only answers in a row count. After an
    approval, the run publishes the work. Handing the task to the owner starts the
    count again.
    """
    rounds, last = 0, None
    for entry in runlog.of(entries, project):
        if entry.task != number:
            continue
        if entry.event == runlog.CHANGES:
            rounds += 1
        elif entry.event == runlog.NEEDS_OWNER or (last, entry.event) == APPROVED:
            rounds = 0
        last = entry.event
    if rounds > MAX_ROUNDS:
        raise Stop(
            f"the reviewer sent task {number} back {rounds} times in a row, so it goes "
            "to the owner now. Stop as /run-task describes"
        )


def _task_of(entry: Entry) -> tuple[str | None, int | None]:
    """Two projects can both have a task 7."""
    return runlog.key(entry.project), entry.task


def _started_by(entries: list[Entry], run: str) -> set[tuple[str | None, int]]:
    """The tasks that this run was the last one to start."""
    last = {_task_of(e): e.run for e in entries if e.event == runlog.START}
    return {found for found, starter in last.items() if starter == run}


def _unfinished(entries: list[Entry], run: str) -> set[tuple[str | None, int]]:
    """The tasks that this run is working on now."""
    return {
        (name, task)
        for name, task in _started_by(entries, run)
        if since_last_result(runlog.of(entries, name), task)
    }


def _check_beside(
    issues: list[dict],
    entries: list[Entry],
    run: str,
    number: int,
    schedule: Schedule | None,
    project: str | None,
) -> None:
    """Stop unless this run may start another task next to this one."""
    if schedule is None or schedule.tasks_at_once < 2:
        raise Stop("schedule.toml allows one task at a time")
    check_owner(entries, run, number, project)
    unfinished = _unfinished(entries, run)
    this = (runlog.key(project), number)
    if this not in unfinished:
        raise Stop(f"run {run} has finished task {number}, so nothing is beside it")
    if any(name != this[0] for name, _ in unfinished):
        raise Stop(f"run {run} is also working in another project")
    if len(unfinished) >= schedule.tasks_at_once:
        words = {2: "two", 3: "three"}
        raise Stop(f"run {run} is already working on {words[len(unfinished)]} tasks")
    for issue in issues:
        if (this[0], issue["number"]) in unfinished and _is_idea(issue):
            idea = issue["number"]
            raise Stop(f"task {idea} is an idea for an app, which is built alone")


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
    is_over = last.event == runlog.STOP or expired(last, now)
    if run.startswith(MANAGED) and any(e.run == run for e in entries):
        if last.run != run or is_over:
            raise Stop(f"supervised run {run} has expired or been replaced")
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
    chosen: tuple[str | None, int],
    night: datetime,
    now: datetime,
    schedule: Schedule,
) -> None:
    limit = schedule.task_limit(now)
    started = {
        _task_of(e) for e in entries if e.event == runlog.START and e.at >= night
    }
    this = (runlog.key(chosen[0]), chosen[1])
    if limit is not None and this not in started and len(started) >= limit:
        raise Stop(f"tonight's limit of {limit} tasks is reached")


def ready_numbers(issues: list[dict]) -> list[int]:
    """The numbers of the tasks that are approved and complete."""
    numbers = []
    for issue in issues:
        try:
            numbers.append(task.from_issue(issue).number)
        except task.NotReady:
            continue
    return numbers


def since_last_result(entries: list[Entry], number: int) -> list[Entry] | None:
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
