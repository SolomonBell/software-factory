"""Turns a night of work into one short message for the owner."""

import re
from datetime import UTC, datetime, timedelta

from software_factory import queue, runlog, task
from software_factory.projects import FILENAME, Project
from software_factory.runlog import Entry
from software_factory.settings import SettingsError

DAY = timedelta(hours=24)
BROKEN = "Main is broken, and new tasks wait for your answer to this"
READY = "Ready for your yes"
WAITING = "Waiting for an answer"
_GIVEN_UP = (
    f"Given up after {queue.MAX_ATTEMPTS} attempts that were cut off. "
    "No scheduled run tries these again.\n"
    "Type /run-task with {} in Claude Code, "
    "or split the task into smaller ones and close it"
)
GIVEN_UP = _GIVEN_UP.format("the number")
# With several projects, a number alone would mean the home repo.
GIVEN_UP_IN_PROJECTS = _GIVEN_UP.format("the project and the number")
UNFINISHED = "Unfinished"
OLD = "Open for more than 24 hours"
CLOSED = "Closed or no longer labeled ready"
NOTHING = "Nothing was worked on in the last 24 hours."
NO_NEWS = "No news"
NOT_READ = "Not read, so something may wait there"
ALL_PAUSED = "Every project is paused, and nothing waits for you."
# The groups that wait for the owner, and all groups in the order for all projects.
NEEDS_YOU = (BROKEN, READY, WAITING, OLD)
ORDER = (*NEEDS_YOU, CLOSED, UNFINISHED, GIVEN_UP)
# How many numbers of finished tasks one project's line names, for all projects.
MOST_NUMBERS = 10


def text(
    items: list[dict], log: list[Entry], now: datetime, project: str | None = None
) -> str:
    """Sum up the last 24 hours from GitHub's open items and the run log.

    The log says what was worked on. GitHub says how it stands now, because the
    log can miss a run's last step or be older than the owner's answer.
    Tasks that were given up are listed however old their last work is.

    log is the whole run log, because the end of a run belongs to no project.
    project is its name for the project that the items are from.
    """
    groups, worked = _find(items, log, now, project)
    closed = groups.pop(CLOSED)
    parts = [] if worked else [NOTHING]
    parts += [_group(name, lines) for name, lines in groups.items() if lines]
    if closed:
        parts.append(f"{CLOSED}: {', '.join(closed)}")
    return "\n\n".join(parts)


def text_of_all(
    lists: dict[str, list[dict]],
    listed: list[Project],
    log: list[Entry],
    now: datetime,
) -> str:
    """Sum up every project in one message, with what needs the owner first.

    lists has GitHub's open items for each project's name, and listed is the
    list from projects.toml.
    """
    lists = _by_name(lists, listed)
    groups = {heading: [] for heading in (*ORDER, NO_NEWS, NOT_READ)}
    for project in listed:
        items = lists.get(project.name.lower())
        if items is None:
            groups[NOT_READ].append(project.name)
            continue
        # In this order, the pull requests that undo a change are by number too.
        items = sorted(items, key=lambda item: item["number"])
        name = None if project.home else project.name
        found, _ = _find(items, log, now, name, old_questions=True)
        if project.paused and not any(found[heading] for heading in NEEDS_YOU):
            continue
        if not any(found.values()):
            groups[NO_NEWS].append(project.name)
        closed = found.pop(CLOSED)
        if closed:
            groups[CLOSED].append(f"{project.name}: {_counted(closed)}")
        for heading, lines in found.items():
            groups[heading] += [f"{project.name} {line}" for line in lines]

    parts = [
        _group(GIVEN_UP_IN_PROJECTS if heading == GIVEN_UP else heading, lines)
        for heading, lines in groups.items()
        if lines
    ]
    return "\n\n".join(parts) or ALL_PAUSED


def _counted(numbers: list[str]) -> str:
    """Say how many tasks there are and name the newest, which count highest."""
    total = len(numbers)
    named = ", ".join(numbers[-MOST_NUMBERS:])
    if total > MOST_NUMBERS:
        named += f" and {total - MOST_NUMBERS} more"
    return f"{total} task{'' if total == 1 else 's'} ({named})"


def _by_name(
    lists: dict[str, list[dict]], listed: list[Project]
) -> dict[str, list[dict]]:
    """The lists by name in lower case, as GitHub ignores case in names."""
    if len({name.lower() for name in lists}) < len(lists):
        raise SettingsError(["a project is given twice"])
    known = {project.name.lower() for project in listed}
    problems = [
        f"not in {FILENAME}: {name.lower()}"
        for name in lists
        if name.lower() not in known
    ]
    problems += [
        f"the input for {name} must be a list"
        for name, items in lists.items()
        if not isinstance(items, list)
    ]
    if problems:
        raise SettingsError(problems)
    return {name.lower(): items for name, items in lists.items()}


def _group(heading: str, lines: list[str]) -> str:
    return "\n".join([f"{heading}:", *(f"- {line}" for line in lines)])


def _find(
    items: list[dict],
    log: list[Entry],
    now: datetime,
    project: str | None,
    old_questions: bool = False,
) -> tuple[dict[str, list[str]], bool]:
    """One project's tasks by group, and whether anything was worked on.

    old_questions lists every open question, however old its last work is.
    """
    entries = runlog.of(log, project)
    # Older open-list exports omit state. Filter once for all action groups.
    items = [item for item in items if item.get("state", "open") == "open"]
    issues = _issues(items)
    pulls = _factory_pulls(items)
    worked_on = sorted({e.task for e in entries if e.task and e.at >= now - DAY})

    given_up = _given_up(issues, pulls, entries, _working_run(log, now))

    groups = {
        BROKEN: _undos(items),
        READY: [],
        WAITING: [],
        GIVEN_UP: [_line(number, issues[number]) for number in given_up],
        UNFINISHED: [],
        OLD: [],
        CLOSED: [],
    }
    numbers = set(worked_on)
    if old_questions:
        numbers |= {n for n, issue in issues.items() if _needs_owner(issue)}
    for number in sorted(numbers):
        if number in given_up:
            continue
        issue, pull = issues.get(number), pulls.get(number)
        if issue and _needs_owner(issue):
            groups[WAITING].append(_line(number, issue))
        elif pull:
            group = READY if _for_review(pull) else UNFINISHED
            groups[group].append(_line(number, issue or pull, pull))
            del pulls[number]  # So it isn't listed again as an old one.
        elif issue:
            groups[UNFINISHED].append(_line(number, issue))
        else:
            groups[CLOSED].append(f"#{number}")

    for number, pull in sorted(pulls.items()):
        if datetime.fromisoformat(pull["created_at"]) < now - DAY:
            groups[OLD].append(_line(number, pull, pull))

    return groups, bool(worked_on)


def _issues(items: list[dict]) -> dict[int, dict]:
    """The issues by number. GitHub's issue list has pull requests in it too."""
    return {
        item["number"]: item
        for item in items
        if "head" not in item and "pull_request" not in item
    }


def _for_review(pull: dict) -> bool:
    """Older open-list snapshots omitted draft and base branch metadata."""
    return (
        pull.get("draft", False) is False and pull["base"].get("ref", "main") == "main"
    )


def _factory_pulls(items: list[dict]) -> dict[int, dict]:
    """The factory's own pull requests, by the number of their task."""
    pulls = {}
    for item in items:
        if "head" not in item:
            continue
        branch = queue.branch_of(item)
        if found := re.fullmatch(r"claude/factory-(\d+)", branch or ""):
            number = int(found[1])
            if number not in pulls or _for_review(item):
                pulls[number] = item
    return pulls


def _given_up(
    issues: dict[int, dict],
    pulls: dict[int, dict],
    entries: list[Entry],
    working: str | None,
) -> list[int]:
    """The ready tasks that the queue skips because they were cut off too often.

    The last attempt of the run that is still working isn't cut off yet.
    """
    found = []
    for number in sorted(queue.ready_numbers(list(issues.values()))):
        history = queue.since_last_result(entries, number)
        if number in pulls or not history or history[-1].run == working:
            continue
        attempts = sum(entry.event == runlog.START for entry in history)
        if attempts >= queue.MAX_ATTEMPTS:
            found.append(number)
    return found


def _working_run(log: list[Entry], now: datetime) -> str | None:
    """The run that is still working, by the same rule as the queue's."""
    if not log or log[-1].event == runlog.STOP or queue.expired(log[-1], now):
        return None
    return log[-1].run


def _undos(items: list[dict]) -> list[str]:
    """Pull requests that undo a change. The queue waits for them."""
    branches = [(queue.branch_of(item) or "", item) for item in items if "head" in item]
    return [
        _line(item["number"], item, item)
        for branch, item in branches
        if branch.startswith(queue.UNDO)
    ]


def _needs_owner(issue: dict) -> bool:
    return task.NEEDS_OWNER in {label["name"] for label in issue["labels"]}


def _line(number: int, titled: dict, pull: dict | None = None) -> str:
    link = f" {pull['html_url']}" if pull else ""
    return f"#{number}: {titled['title']}{link}"


def claim_status(log: list[Entry], now: datetime) -> str:
    """Describe shared ownership without including project or worker identifiers."""
    if not log:
        return "Queue · No activity recorded."
    last = log[-1]
    at = last.at.astimezone(UTC)
    if last.event == runlog.STOP:
        return f"Queue · Stopped at {at.isoformat()}. Claim released."
    managed = last.run.startswith(queue.MANAGED)
    deadline = at + (queue.LEASE if managed else queue.SILENCE)
    mode = "Supervised" if managed else "Standard"
    status = "expired" if queue.expired(last, now) else "expires unless renewed"
    activity = "Last activity"
    if last.event == "heartbeat":
        activity = "Heartbeat only, progress unconfirmed"
    return (
        f"Queue · {mode}. {activity} at {at.isoformat()}. "
        f"Claim {status} at {deadline.isoformat()}. Schedule and pauses apply."
    )
