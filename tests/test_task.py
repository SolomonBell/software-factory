import io
import json
import re
from pathlib import Path

import pytest

from software_factory.cli import main
from software_factory.task import NotReady, Task, from_issue

BODY = """### Goal

Greet people by name.

### Done means

- `hello Ada` prints `Hello, Ada`

### Do not touch

_No response_
"""


def issue(**changes):
    return {
        "number": 7,
        "title": "Greet by name",
        "body": BODY,
        "state": "open",
        "author_association": "OWNER",
        "labels": [{"name": "ready"}],
    } | changes


def test_a_ready_issue_becomes_a_task():
    assert from_issue(issue()) == Task(
        number=7,
        title="Greet by name",
        goal="Greet people by name.",
        done="- `hello Ada` prints `Hello, Ada`",
        avoid="",
    )


def test_windows_line_endings_are_read():
    assert from_issue(issue(body=BODY.replace("\n", "\r\n"))) == from_issue(issue())


def test_other_headings_stay_inside_their_field():
    body = BODY.replace("by name.", "by name.\n\n### Example\n\nAda")
    assert from_issue(issue(body=body)).goal.endswith("### Example\n\nAda")


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"author_association": "NONE"}, "the repo's owner did not write it"),
        ({"author_association": "CONTRIBUTOR"}, "the repo's owner did not write it"),
        ({"labels": []}, "it has no ready label"),
        ({"state": "closed"}, "it is closed"),
        ({"pull_request": {}}, "it is a pull request"),
        (
            {"labels": [{"name": "ready"}, {"name": "needs-owner"}]},
            "it is waiting for the owner (needs-owner)",
        ),
        ({"body": BODY.replace("Greet people by name.", "")}, "Goal is empty"),
    ],
)
def test_one_reason_is_enough_to_refuse(changes, reason):
    with pytest.raises(NotReady) as caught:
        from_issue(issue(**changes))
    assert caught.value.problems == [reason]


def test_an_issue_with_no_text_lists_both_gaps():
    with pytest.raises(NotReady) as caught:
        from_issue(issue(body=None))
    assert caught.value.problems == ["Goal is empty", "Done means is empty"]


def test_command_prints_the_task(monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(issue())))
    assert main(["task"]) == 0
    assert "## Goal\n\nGreet people by name." in capsys.readouterr().out


def test_command_refuses_and_says_why(monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(issue(labels=[]))))
    assert main(["task"]) == 1
    assert capsys.readouterr().err == "error: it has no ready label\n"


def test_the_text_to_copy_for_an_idea_is_accepted(monkeypatch):
    repo = Path(__file__).parents[1]
    guide = (repo / "docs" / "ideas.md").read_text(encoding="utf-8")
    section = guide.split("## Without the form\n")[1].split("\n## ")[0]
    body = section.split("```markdown\n")[1].split("```")[0]
    form = repo / ".github" / "ISSUE_TEMPLATE" / "idea.yml"
    labels = re.findall(r"^ +label: (.+)$", form.read_text(encoding="utf-8"), re.M)
    assert re.findall(r"^### (.+)$", body, re.M) == labels

    idea = issue(body=body, labels=[{"name": "idea"}, {"name": "ready"}])
    task = from_issue(idea)
    assert task.goal and task.done and task.avoid
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(idea)))
    assert main(["task"]) == 0
