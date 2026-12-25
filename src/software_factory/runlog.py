"""The run log: what each run did, kept on its own branch on GitHub.

GitHub accepts a push only if it builds on the newest version of a branch. So when
two runs add an entry at the same moment, one of them is refused. That makes the
log a safe place to claim a task as well.
"""

import json
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

from software_factory import git

BRANCH = "claude/factory-log"
REF = f"refs/heads/{BRANCH}"
FILENAME = "log.jsonl"
# Vercel publishes every branch unless a file on the branch says no.
OFFLINE = ("vercel.json", '{"git": {"deploymentEnabled": false}}\n')
TRIES = 5

START = "start"
STEPS = ("plan", "build", "check", "review", "publish")
RESULTS = ("pull-request", "needs-owner")
STOP = "stop"


class LogError(Exception):
    """The log can't be read or written, so the run must not continue."""


@dataclass(frozen=True)
class Entry:
    at: datetime
    run: str
    event: str  # START, one of STEPS, one of RESULTS, or STOP.
    task: int | None = None


def read(root: Path) -> list[Entry]:
    return _read(root)[0]


def append(root: Path, make: Callable[[list[Entry]], Entry]) -> Entry:
    """Add the entry that make returns for the newest log.

    If another run writes first, make is called again with its entry included.
    """
    for _ in range(TRIES):
        entries, parent = _read(root)
        entry = make(entries)
        if _push(root, [*entries, entry], parent):
            return entry
    raise LogError(f"the run log on {BRANCH} kept changing, so nothing was added")


def _read(root: Path) -> tuple[list[Entry], str | None]:
    if not git.run(root, "ls-remote", "origin", REF).strip():
        return [], None
    git.run(root, "fetch", "--quiet", "origin", REF)
    parent = git.run(root, "rev-parse", "FETCH_HEAD").strip()
    text = git.run(root, "show", f"{parent}:{FILENAME}")
    try:
        entries = [_parse(line) for line in text.splitlines()]
    except (AttributeError, KeyError, TypeError, ValueError) as error:
        raise LogError(f"the run log on {BRANCH} is damaged: {error!r}") from None
    return entries, parent


def _parse(line: str) -> Entry:
    data = json.loads(line)
    at = datetime.fromisoformat(data.pop("at"))
    if at.tzinfo is None:
        raise ValueError("a time has no time zone")
    return Entry(at=at, **data)


def file_line(root: Path, name: str, text: str) -> str:
    """Save a file in git and return its line for `git mktree`."""
    blob = git.run(root, "hash-object", "-w", "--stdin", input=text).strip()
    return f"100644 blob {blob}\t{name}\n"


def _push(root: Path, entries: list[Entry], parent: str | None) -> bool:
    """Whether GitHub accepted the new version."""
    lines = [json.dumps(asdict(e) | {"at": e.at.isoformat()}) for e in entries]
    text = "\n".join(lines) + "\n"
    lines = [file_line(root, FILENAME, text), file_line(root, *OFFLINE)]
    tree = git.run(root, "mktree", input="".join(lines)).strip()
    last = entries[-1]
    about = f" task {last.task}" if last.task else ""
    parents = ["-p", parent] if parent else []
    message = f"Run {last.run}:{about} {last.event}"
    commit = git.run(root, "commit-tree", tree, *parents, "-m", message).strip()
    try:
        git.run(root, "push", "--quiet", "origin", f"{commit}:{REF}")
    except git.GitError:
        # Only another run's entry is worth a retry.
        newest = git.run(root, "ls-remote", "origin", REF).split()
        if (newest[0] if newest else None) == parent:
            raise
        return bool(newest) and newest[0] == commit
    return True
