"""Shows why the reviewer sent work back, so that mistakes can become lessons.

The run log keeps each reason as "KIND: what was wrong". The lessons themselves are in
a project's factory.toml, where the builder reads them.
"""

from software_factory import secrets
from software_factory.runlog import Entry

KINDS = {
    "missed-case": "an input or situation that the work didn't handle",
    "wrong": "it did something else than the task asks",
    "tests": "a test was missing, too weak or loosened",
    "docs": "the README or another document was wrong or incomplete",
    "extra": "it did more than the task asks",
    "security": "a security problem",
    "other": "anything else",
}
MOST_LETTERS = 200
# One task can be bad luck. A pattern needs at least this many.
PATTERN = 2


def reason(text: str) -> str:
    """Check one reason, as it is typed in a command. Raises ValueError."""
    kind, colon, what = (part.strip() for part in text.partition(":"))
    what = " ".join(what.split())
    if not colon or kind not in KINDS or not what:
        raise ValueError(f'must be "KIND: what was wrong", with {", ".join(KINDS)}')
    if len(what) > MOST_LETTERS:
        raise ValueError(f"must be at most {MOST_LETTERS} characters after the kind")
    if secrets.in_text(what):
        # The log is on GitHub. Don't repeat the text here either.
        raise ValueError("looks like it contains a password or key")
    return f"{kind}: {what}"


def text(entries: list[Entry]) -> str:
    """All reasons by kind. The kinds that the most tasks had come first."""
    found: dict[str, list[tuple[int, str]]] = {}
    for entry in entries:
        for why in entry.why:
            kind, _, what = why.partition(": ")
            found.setdefault(kind, []).append((entry.task, what))
    if not found:
        return "The run log has no reasons from the reviewer yet."
    tasks = {kind: {task for task, _ in points} for kind, points in found.items()}
    parts = []
    for kind in sorted(found, key=lambda kind: (-len(tasks[kind]), kind)):
        count = len(tasks[kind])
        head = f"{kind}: {count} task{'' if count == 1 else 's'}"
        if count >= PATTERN:
            head += ", so there may be a pattern"
        about = KINDS.get(kind)
        lines = [f"{head} ({about})" if about else head]
        lines += [f"  #{task} {what}" for task, what in found[kind]]
        parts.append("\n".join(lines))
    return "\n\n".join(parts)
