import re
from datetime import UTC, datetime, timedelta

from conftest import output, refusal

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
FULL_DAYS = [
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
]


def write(folder, start, end, reset_day, unlimited=2):
    (folder / "schedule.toml").write_text(
        'timezone = "Etc/UTC"\n'
        f'start = "{start:%H}:00"\nend = "{end:%H}:00"\n'
        f'weekly_reset_day = "{reset_day}"\nweekly_reset_time = "12:00"\n'
        f"tasks_per_night = 5\nunlimited_nights = {unlimited}\n"
    )


def says_working(line):
    yes = r"now|currently|within|inside|during|at the moment|working (until|hours)"
    no = r"(\bnot|n't) (currently |now )?(with|in|dur|work)|outside"
    return bool(re.search(yes, line, re.I)) and not re.search(no, line, re.I)


def wording(line):
    """A line without its days and numbers, which always differ."""
    return re.sub(r"\d+|\b(" + "|".join(DAYS + FULL_DAYS) + r")\b", "", line)


def nights(text):
    """The last seven lines that name a day and hold the hours."""
    lines = [line for line in text.splitlines() if re.search(r"\d\d:00", line)]
    return [line for line in lines if any(day in line for day in DAYS)][-7:]


def test_lists_seven_nights_in_order(factory, tmp_path):
    now = datetime.now(UTC)
    start, end = now + timedelta(hours=3), now + timedelta(hours=5)
    write(tmp_path, start, end, "Monday")
    found = nights(output(factory("schedule")))
    assert len(found) == 7
    for number, line in enumerate(found):
        day = start + timedelta(days=number)
        assert DAYS[day.weekday()] in line
        assert re.search(rf"\b0?{day.day}\b", line)
        assert f"{start:%H}:00" in line
        assert f"{end:%H}:00" in line
        assert "UTC" in line


def test_the_last_nights_before_the_reset_have_no_limit(factory, tmp_path):
    now = datetime.now(UTC)
    start, end = now + timedelta(hours=3), now + timedelta(hours=5)
    reset = start + timedelta(days=4)
    # The reset is at noon, so whether that day's own night counts depends on the hour.
    write(tmp_path, start, end, FULL_DAYS[reset.weekday()])
    last = 4 if start.hour < 12 else 3
    lines = nights(output(factory("schedule")))
    unlimited = [n for n, line in enumerate(lines) if "no limit" in line.lower()]
    assert unlimited == [last - 1, last]
    assert all(re.search(r"\b5\b", lines[n]) for n in {0, 1, 5, 6} - set(unlimited))


def test_says_when_it_is_within_working_hours(factory, tmp_path):
    now = datetime.now(UTC)
    # These hours also cross midnight, unless it is close to noon.
    write(tmp_path, now - timedelta(hours=11), now + timedelta(hours=11), "Monday")
    inside = output(factory("schedule")).strip().splitlines()[0]
    write(tmp_path, now + timedelta(hours=3), now + timedelta(hours=5), "Monday")
    outside = output(factory("schedule")).strip().splitlines()[0]
    assert says_working(inside)
    assert wording(inside) != wording(outside)


def test_a_missing_or_wrong_file_is_an_error(factory, tmp_path):
    assert "schedule" in refusal(factory("schedule"))
    now = datetime.now(UTC)
    write(tmp_path, now, now + timedelta(hours=2), "Monday")
    path = tmp_path / "schedule.toml"
    path.write_text(path.read_text().replace("Etc/UTC", "Mars/Base"))
    assert "timezone" in refusal(factory("schedule"))


def test_the_docs_show_the_command(project):
    assert "factory schedule" in (project / "README.md").read_text()
    assert "factory schedule" in (project / "docs/schedule.md").read_text()
