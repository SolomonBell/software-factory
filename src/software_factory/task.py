"""Decides whether a GitHub issue is a task the factory may start."""

import re
from dataclasses import dataclass

READY = "ready"
NEEDS_OWNER = "needs-owner"
EMPTY = "_No response_"  # What GitHub writes for a form field left blank.


class NotReady(Exception):
    """The factory must not start this issue. Lists every reason."""

    def __init__(self, reasons: list[str]):
        self.reasons = reasons
        super().__init__("; ".join(reasons))


@dataclass(frozen=True)
class Task:
    number: int
    title: str
    goal: str
    done: str
    avoid: str


def from_issue(issue: dict) -> Task:
    """Read an issue in the shape that GitHub's REST API returns."""
    labels = {label["name"] for label in issue["labels"]}
    sections = split_sections(issue["body"] or "")
    goal, done = sections.get("Goal", ""), sections.get("Done means", "")

    checks = [
        ("pull_request" not in issue, "it is a pull request"),
        (issue["state"] == "open", "it is closed"),
        # Anyone can open an issue in a public repo, and agents follow what it says.
        (issue["author_association"] == "OWNER", "the repo's owner did not write it"),
        (READY in labels, f"it has no {READY} label"),
        (NEEDS_OWNER not in labels, f"it is waiting for the owner ({NEEDS_OWNER})"),
        (goal, "Goal is empty"),
        (done, "Done means is empty"),
    ]
    reasons = [reason for passed, reason in checks if not passed]
    if reasons:
        raise NotReady(reasons)
    return Task(
        number=issue["number"],
        title=issue["title"],
        goal=goal,
        done=done,
        avoid=sections.get("Do not touch", ""),
    )


def split_sections(body: str) -> dict[str, str]:
    """Split the text that the issue form produces into its fields."""
    parts = re.split(
        r"^### (Goal|Done means|Do not touch)[ \t]*$",
        body.replace("\r\n", "\n"),
        flags=re.MULTILINE,
    )
    fields = {}
    for name, text in zip(parts[1::2], parts[2::2], strict=True):
        text = text.strip()
        fields.setdefault(name, "" if text == EMPTY else text)
    return fields
