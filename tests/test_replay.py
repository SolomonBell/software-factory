from datetime import UTC, datetime

from software_factory import dashboard, replay
from software_factory.runlog import Entry


def test_demo_has_three_states_and_two_runs_without_remote_content():
    page = replay.sample()
    assert page == replay.sample()
    assert "Simulated tasks" in page
    assert "Needs attention (1)" in page
    assert "In progress (1)" in page
    assert "Pull request recorded (1)" in page
    assert "Run 2 · check" in page
    assert "changes · missed-case" in page
    assert "empty input" not in page
    assert "<script" not in page and "https:" not in page
    assert page.count("<details>") == page.count("</details>") == 7


def test_timeline_redacts_private_fields_and_escapes_task_labels():
    entry = Entry(
        datetime.now(UTC),
        "private-run",
        "changes",
        1,
        why=("private-category: private-text",),
    )
    view = dashboard._timeline("<script>", [entry], UTC)
    assert "private" not in view
    assert "changes · other" in view
    assert "&lt;script&gt;" in view
    assert "First review (inferred) · unknown" in view


def test_history_groups_newest_first_and_keeps_incomplete_reviews_unknown():
    now = datetime.now(UTC)
    rows = {
        1: [Entry(now.replace(year=2020), "x", "start", 1)],
        2: [Entry(now.replace(year=2021), "x", "review", 2)],
    }
    text = dashboard._timelines(rows, UTC)
    assert text.index("Task #2") < text.index("Task #1")
    assert text.count("· unknown") == 2
