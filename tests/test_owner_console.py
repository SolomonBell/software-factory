import importlib.util
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

TOOL = Path(__file__).parents[1] / "tools" / "console" / "dashboard.py"
spec = importlib.util.spec_from_file_location("owner_console", TOOL)
ui = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ui)

NOW = datetime(2026, 12, 30, tzinfo=UTC)


def issue(label="ready"):
    return dict(
        number=17,
        title="Issue",
        body="### Goal\nTest\n### Done means\nPass",
        author_association="OWNER",
        state="open",
        labels=[dict(name=label)],
    )


def event(name, minutes=0):
    return json.dumps(
        dict(
            event=name,
            task=17,
            run="supervised-test",
            at=(NOW - timedelta(minutes=minutes)).isoformat(),
        )
    )


def view(items, events=(), pulls=()):
    return ui.snapshot(
        "owner/example", items, pulls, "\n".join(events), NOW, ui.schedule.load(ui.ROOT)
    )


def test_eligible_and_draft():
    assert view([issue()])["tasks"][0][2] == 0
    assert view([issue("other")])["tasks"][0][2] == 7
    assert view([issue("needs-owner")])["tasks"][0][2] == 5


def test_owner_pause():
    assert view([issue("pause")])["pauses"] == [17]
    assert not view([dict(issue("pause"), author_association="NONE")])["pauses"]


def test_worker_states_and_expiry():
    for name, code in [("plan", 1), ("build", 2), ("review", 3), ("needs-owner", 5)]:
        assert view([issue()], [event("start"), event(name)])["tasks"][0][2] == code
    assert view([issue()], [event("start", 18)])["tasks"][0][2] == 0


def test_pull_state_overrides_claim():
    pr = dict(
        number=29,
        head=dict(repo=dict(id=3), ref="claude/factory-17"),
        base=dict(repo=dict(id=3)),
        state="open",
        draft=False,
        title="Fix",
    )
    assert len(view([issue()], pulls=[pr])["tasks"]) == 1
    assert view([], pulls=[pr])["tasks"][0][2] == 4
    assert view([], pulls=[dict(pr, state="closed")])["tasks"] == []
    merged = dict(pr, state="closed", merged_at=NOW.isoformat())
    assert view([], pulls=[merged])["tasks"][0][2] == 6
    assert (
        view([], pulls=[dict(merged, head=dict(pr["head"], repo=dict(id=7)))])["tasks"]
        == []
    )


def test_safe_embed():
    name = "</script><script>alert(4)</script>"
    page = ui.render(view([dict(issue(), title=name)]))
    assert name.encode() not in page
    for placeholder in (b"FONTDATA", b"LOGODATA", b"ICONSJSON", b"SNAPSHOT"):
        assert placeholder not in page


def test_demo_never_needs_network():
    assert b"Demo mode" in ui.render()
