import io
import re
from datetime import UTC, date, datetime, timedelta

import pytest
from test_schedule import SETTINGS, at, parse
from test_task import issue

from software_factory import cli, commands, queue, upcoming
from software_factory.runlog import Entry

WEEK = """\
Monday 2027-01-04, 23:00 to 07:00 America/New_York, 2 tasks
Tuesday 2027-01-05, 23:00 to 07:00 America/New_York, 2 tasks
Wednesday 2027-01-06, 23:00 to 07:00 America/New_York, 2 tasks
Thursday 2027-01-07, 23:00 to 07:00 America/New_York, 2 tasks
Friday 2027-01-08, 23:00 to 07:00 America/New_York, no limit
Saturday 2027-01-09, 23:00 to 07:00 America/New_York, no limit
Sunday 2027-01-10, 23:00 to 07:00 America/New_York, 2 tasks"""
NOW_LINE = "Within working hours now, until 07:00."


def lines(now, **changes):
    return upcoming.text(parse(**changes), now).splitlines()


def dates(nights):
    return [re.search(r"\d{4}-\d\d-\d\d", night)[0] for night in nights]


def write_schedule(root, **changes):
    settings = SETTINGS | changes
    text = "\n".join(f"{key} = {value!r}" for key, value in settings.items())
    (root / "schedule.toml").write_text(text)


def test_the_next_seven_nights_are_listed():
    assert upcoming.text(parse(), at("2027-01-04 12:00")) == WEEK


@pytest.mark.parametrize("limit, words", [(1, "1 task"), (0, "0 tasks")])
def test_small_limits_are_worded_correctly(limit, words):
    first = lines(at("2027-01-04 12:00"), tasks_per_night=limit)[0]
    assert first.endswith(f"America/New_York, {words}")


@pytest.mark.parametrize(
    "now, is_working, first",
    [
        ("2027-01-04 22:59", False, "Monday 2027-01-04"),
        ("2027-01-04 23:00", True, "Tuesday 2027-01-05"),
        ("2027-01-05 02:00", True, "Tuesday 2027-01-05"),
        ("2027-01-05 06:59", True, "Tuesday 2027-01-05"),
        ("2027-01-05 07:00", False, "Tuesday 2027-01-05"),
    ],
)
def test_the_first_line_says_if_it_is_working_hours_now(now, is_working, first):
    found = lines(at(now))
    assert (found[0] == NOW_LINE) == is_working
    nights = found[1:] if is_working else found
    assert len(nights) == 7
    assert nights[0].startswith(f"{first}, ")


def test_hours_within_one_day_are_listed_too():
    hours = {"start": "09:00", "end": "15:00"}
    before = lines(at("2027-01-04 08:59"), **hours)
    assert before[0].startswith("Monday 2027-01-04, 09:00 to 15:00 ")
    during = lines(at("2027-01-04 10:00"), **hours)
    assert during[0] == "Within working hours now, until 15:00."
    assert during[1].startswith("Tuesday 2027-01-05, ")


def test_the_limit_is_the_one_when_the_night_starts():
    # The week resets during Saturday's night.
    found = lines(at("2027-01-04 12:00"), weekly_reset_time="01:00")
    assert found[5].startswith("Saturday 2027-01-09, ")
    assert found[5].endswith(", no limit")
    assert found[6].startswith("Sunday 2027-01-10, ")
    assert found[6].endswith(", 2 tasks")


def test_the_queue_uses_the_limits_shown():
    shown = lines(at("2027-01-04 12:00"))
    for night in shown:
        start = at(f"{dates([night])[0]} 23:00")
        started = [Entry(start, "run", "start", number) for number in (5, 6)]

        def pick(entries, start=start):
            return queue.pick([issue()], entries, "run", start, parse())

        assert pick(started[:1]).task == 7
        if night.endswith(", no limit"):
            assert pick(started).task == 7
        else:
            with pytest.raises(queue.Stop, match="limit of 2"):
                pick(started)


def test_dates_are_in_the_schedules_time_zone():
    # Already Tuesday in UTC, but still Monday 22:00 in New York.
    assert "\n".join(lines(datetime(2027, 1, 5, 3, tzinfo=UTC))) == WEEK


@pytest.mark.parametrize("changes_on", [date(2027, 3, 14), date(2027, 11, 7)])
def test_no_night_is_lost_or_repeated_when_the_clocks_change(changes_on):
    days = [changes_on + timedelta(days=n) for n in range(-3, 4)]
    found = lines(at(f"{days[0]} 12:00").astimezone(UTC))
    assert dates(found) == [str(day) for day in days]
    assert all(", 23:00 to 07:00 America/New_York, " in night for night in found)


def test_the_command_reads_the_schedule_and_the_clock(tmp_path, monkeypatch, capsys):
    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return at("2027-01-04 12:00").astimezone(tz)

    monkeypatch.setattr(commands, "datetime", Clock)
    write_schedule(tmp_path)
    assert cli.main(["schedule", str(tmp_path)]) == 0
    assert capsys.readouterr().out == f"{WEEK}\n"


@pytest.mark.parametrize(
    "content, message",
    [
        (None, "no schedule.toml"),
        ("start =", "not valid TOML"),
        ({"start": "11pm", "tasks_per_night": -1}, "start must be"),
    ],
)
def test_errors_are_the_same_as_for_next(
    content, message, tmp_path, monkeypatch, capsys
):
    if isinstance(content, dict):
        write_schedule(tmp_path, **content)
    elif content:
        (tmp_path / "schedule.toml").write_text(content)

    assert cli.main(["schedule", str(tmp_path)]) == 1
    shown = capsys.readouterr()
    monkeypatch.setattr("sys.stdin", io.StringIO("[]"))
    assert cli.main(["next", str(tmp_path)]) == 1
    assert shown.err == capsys.readouterr().err
    assert message in shown.err
    assert shown.out == ""


def test_days_around_the_clock_are_shown():
    found = lines(at("2027-01-04 12:00"), nonstop_until=date(2027, 1, 5))
    assert found[0] == "Working around the clock through 2027-01-05."
    assert found[1] == "Tuesday 2027-01-05, all day America/New_York, no limit"
    assert found[2] == WEEK.splitlines()[2]
    assert len(found) == 8
