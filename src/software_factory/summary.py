"""Turns a night of work into one short message for the owner."""

import re
from datetime import datetime, timedelta

from software_factory import queue, task
from software_factory.runlog import Entry

DAY = timedelta(hours=24)
BROKEN = "Main is broken, and new tasks wait for your answer to this"
READY = "Ready for your yes"
WAITING = "Waiting for an answer"
UNFINISHED = "Unfinished"
OLD = "Open for more than 24 hours"
NOTHING = "Nothing was worked on in the last 24 hours."


def text(items: list[dict], entries: list[Entry], now: datetime) -> str:
    """Sum up the last 24 hours from GitHub's open items and the run log.

    The log says what was worked on. GitHub says how it stands now, because the
    log can miss a run's last step or be older than the owner's answer.
    """
    issues = _issues(items)
    pulls = _factory_pulls(items)
    worked_on = sorted({e.task for e in entries if e.task and e.at >= now - DAY})

    groups = {BROKEN: _undos(items), READY: [], WAITING: [], UNFINISHED: [], OLD: []}
    gone = []
    for number in worked_on:
        issue, pull = issues.get(number), pulls.get(number)
        if issue and _needs_owner(issue):
            groups[WAITING].append(_line(number, issue))
        elif pull:
            groups[READY].append(_line(number, issue or pull, pull))
            del pulls[number]  # So it isn't listed again as an old one.
        elif issue:
            groups[UNFINISHED].append(_line(number, issue))
        else:
            gone.append(f"#{number}")

    for number, pull in sorted(pulls.items()):
        if datetime.fromisoformat(pull["created_at"]) < now - DAY:
            groups[OLD].append(_line(number, pull, pull))

    parts = [] if worked_on else [NOTHING]
    parts += [
        "\n".join([f"{name}:", *lines]) for name, lines in groups.items() if lines
    ]
    if gone:
        parts.append(f"Closed or no longer labeled ready: {', '.join(gone)}")
    return "\n\n".join(parts)


def _issues(items: list[dict]) -> dict[int, dict]:
    """The issues by number. GitHub's issue list has pull requests in it too."""
    return {
        item["number"]: item
        for item in items
        if "head" not in item and "pull_request" not in item
    }


def _factory_pulls(items: list[dict]) -> dict[int, dict]:
    """The factory's own pull requests, by the number of their task."""
    pulls = {}
    for item in items:
        branch = queue._branch(item) if "head" in item else None
        if found := re.fullmatch(r"claude/factory-(\d+)", branch or ""):
            pulls[int(found[1])] = item
    return pulls


def _undos(items: list[dict]) -> list[str]:
    """Pull requests that undo a change. The queue waits for them."""
    branches = [(queue._branch(item) or "", item) for item in items if "head" in item]
    return [
        _line(item["number"], item, item)
        for branch, item in branches
        if branch.startswith(queue.UNDO)
    ]


def _needs_owner(issue: dict) -> bool:
    return task.NEEDS_OWNER in {label["name"] for label in issue["labels"]}


def _line(number: int, titled: dict, pull: dict | None = None) -> str:
    link = f" {pull['html_url']}" if pull else ""
    return f"- #{number}: {titled['title']}{link}"
