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
from software_factory.errors import FactoryError

BRANCH = "claude/factory-log"
REF = f"refs/heads/{BRANCH}"
FILENAME = "log.jsonl"
# Vercel publishes every branch unless a file on the branch says no.
OFFLINE = ("vercel.json", '{"git": {"deploymentEnabled": false}}\n')
TRIES = 5
REMOTE_TIMEOUT = 45

START = "start"
BUILD = "build"
STEPS = ("plan", BUILD, "check", "review", "publish")
MODELS = ("haiku", "sonnet", "opus")  # What a builder may run on.
CHANGES = "changes"  # The reviewer sent the work back.
NEEDS_OWNER = "needs-owner"
RESULTS = ("pull-request", NEEDS_OWNER)
STOP = "stop"


class LogError(FactoryError):
    """The log can't be read or written, so the run must not continue."""


@dataclass(frozen=True)
class Entry:
    at: datetime
    run: str
    event: str  # START, one of STEPS, CHANGES, one of RESULTS, or STOP.
    task: int | None = None
    project: str | None = None  # As owner/repo. None is the repo that has the log.
    why: tuple[str, ...] = ()  # For CHANGES, each as "KIND: what was wrong".
    model: str | None = None  # For BUILD, if the run said which one builds.
    specialists: tuple[str, ...] = ()  # For BUILD, whose instructions the builder has.


def read(root: Path) -> list[Entry]:
    return _read(root)[0]


def of(entries: list[Entry], project: str | None) -> list[Entry]:
    """The entries about one project. GitHub ignores case in names."""
    return [entry for entry in entries if key(entry.project) == key(project)]


def key(project: str | None) -> str | None:
    return project and project.lower()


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
    advertised = git.run(
        root, "ls-remote", "origin", REF, timeout=REMOTE_TIMEOUT
    ).strip()
    if not advertised:
        return [], None
    # A supervisor and its worker can fetch concurrently. Pin the exact
    # advertised commit rather than sharing a mutable FETCH_HEAD.
    parent = advertised.split()[0]
    git.run(
        root,
        "fetch",
        "--quiet",
        "--no-write-fetch-head",
        "origin",
        parent,
        timeout=REMOTE_TIMEOUT,
    )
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
    why = _texts(data.pop("why", []), "the reasons")
    specialists = _texts(data.pop("specialists", []), "the specialists")
    if not isinstance(data.get("model"), str | None):
        raise ValueError("the model is not a text")
    return Entry(at=at, why=why, specialists=specialists, **data)


def _texts(found: object, what: str) -> tuple[str, ...]:
    if not isinstance(found, list) or not all(isinstance(one, str) for one in found):
        raise ValueError(f"{what} are not a list of texts")
    return tuple(found)


def file_line(root: Path, name: str, text: str) -> str:
    """Save a file in git and return its line for `git mktree`."""
    blob = git.run(root, "hash-object", "-w", "--stdin", input=text).strip()
    return f"100644 blob {blob}\t{name}\n"


def _as_dict(entry: Entry) -> dict:
    data = asdict(entry) | {"at": entry.at.isoformat()}
    if entry.project is None:
        del data["project"]
    if not entry.why:
        del data["why"]
    if entry.model is None:
        del data["model"]
    if not entry.specialists:
        del data["specialists"]
    return data


def _push(root: Path, entries: list[Entry], parent: str | None) -> bool:
    """Whether GitHub accepted the new version."""
    lines = [json.dumps(_as_dict(entry)) for entry in entries]
    text = "\n".join(lines) + "\n"
    lines = [file_line(root, FILENAME, text), file_line(root, *OFFLINE)]
    tree = git.run(root, "mktree", input="".join(lines)).strip()
    last = entries[-1]
    about = f" {last.project}" if last.project else ""
    about += f" task {last.task}" if last.task else ""
    parents = ["-p", parent] if parent else []
    message = f"Run {last.run}:{about} {last.event}"
    commit = git.run(root, "commit-tree", tree, *parents, "-m", message).strip()
    try:
        git.run(
            root, "push", "--quiet", "origin", f"{commit}:{REF}", timeout=REMOTE_TIMEOUT
        )
    except git.GitError:
        # Only another run's entry is worth a retry.
        newest = git.run(
            root, "ls-remote", "origin", REF, timeout=REMOTE_TIMEOUT
        ).split()
        if (newest[0] if newest else None) == parent:
            raise
        return bool(newest) and newest[0] == commit
    return True
