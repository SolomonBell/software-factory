import re
from datetime import UTC, datetime

from conftest import output, write_log

ENTRIES = [
    (datetime(2027, 1, 5, 2, 10, tzinfo=UTC), "run-one", "start", 12),
    (datetime(2027, 1, 5, 2, 20, tzinfo=UTC), "run-one", "plan", 12),
    (datetime(2027, 1, 5, 2, 30, tzinfo=UTC), "run-one", "start", 13),
    (datetime(2027, 1, 6, 3, 40, tzinfo=UTC), "run-two", "start", 12),
    (datetime(2027, 1, 6, 3, 50, tzinfo=UTC), "run-two", "build", 12),
]


def steps(text):
    return [line for line in text.splitlines() if "run-" in line]


def test_lists_only_this_tasks_steps_in_order(factory, repo):
    write_log(repo, ENTRIES)
    text = output(factory("history", "12", cwd=repo))
    found = steps(text)
    expected = [
        ("02:10", "run-one", "start"),
        ("02:20", "run-one", "plan"),
        ("03:40", "run-two", "start"),
        ("03:50", "run-two", "build"),
    ]
    assert len(found) == 4
    for line, parts in zip(found, expected, strict=True):
        assert all(part in line for part in parts)
        day = 5 if parts[1] == "run-one" else 6
        date = line.replace(parts[0], "")
        assert re.search(rf"(?<!\d)0?{day}(?!\d)", date)
        assert re.search(r"(?<!\d)0?1(?!\d)|Jan", date)
    assert "UTC" in text


def test_a_blank_line_separates_two_runs(factory, repo):
    write_log(repo, ENTRIES)
    text = output(factory("history", "12", cwd=repo))
    lines = text.splitlines()
    first, second, third, _ = [lines.index(line) for line in steps(text)]
    assert second == first + 1
    assert "" in [line.strip() for line in lines[second:third]]


def test_times_are_in_the_schedules_time_zone(factory, repo):
    write_log(repo, ENTRIES)
    (repo / "schedule.toml").write_text(
        'timezone = "Asia/Tokyo"\nstart = "23:00"\nend = "07:00"\n'
        'weekly_reset_day = "Monday"\nweekly_reset_time = "12:00"\n'
        "tasks_per_night = 2\nunlimited_nights = 2\n"
    )
    text = output(factory("history", "12", cwd=repo))
    assert "11:10" in steps(text)[0]
    assert "Asia/Tokyo" in text or "JST" in text


def test_a_task_without_entries_is_an_error(factory, repo):
    write_log(repo, ENTRIES)
    result = factory("history", "99", cwd=repo)
    assert result.returncode == 1
    assert "99" in (result.stdout + result.stderr).decode()


def test_the_readme_shows_the_command(project):
    assert "factory history" in (project / "README.md").read_text()
