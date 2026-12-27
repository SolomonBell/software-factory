from datetime import date, datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import pytest

from software_factory import schedule
from software_factory.settings import SettingsError

NEW_YORK = ZoneInfo("America/New_York")
SETTINGS = {
    "timezone": "America/New_York",
    "start": "23:00",
    "end": "07:00",
    "weekly_reset_day": "Sunday",
    "weekly_reset_time": "19:00",
    "tasks_per_night": 2,
    "unlimited_nights": 2,
}


def at(text):
    """A New York time. 2027-01-04 is a Monday."""
    return datetime.fromisoformat(text).replace(tzinfo=NEW_YORK)


def parse(**changes):
    return schedule.parse(SETTINGS | changes)


@pytest.mark.parametrize(
    "now, began",
    [
        ("2027-01-04 22:59", None),
        ("2027-01-04 23:00", "2027-01-04 23:00"),
        ("2027-01-05 06:59", "2027-01-04 23:00"),
        ("2027-01-05 07:00", None),
    ],
)
def test_a_night_can_cross_midnight(now, began):
    assert parse().night_start(at(now)) == (began and at(began))


def test_working_hours_can_stay_within_one_day():
    day = parse(start="09:00", end="15:00")
    assert day.night_start(at("2027-01-04 10:00")) == at("2027-01-04 09:00")
    assert day.night_start(at("2027-01-04 15:00")) is None
    assert day.night_start(at("2027-01-04 08:59")) is None


def test_times_are_read_in_the_schedules_time_zone():
    in_utc = datetime(2027, 1, 5, 5, 0, tzinfo=ZoneInfo("UTC"))  # Midnight there.
    assert parse().night_start(in_utc) == at("2027-01-04 23:00")


@pytest.mark.parametrize(
    "now, limit",
    [
        ("2027-01-08 18:59", 2),
        ("2027-01-08 19:00", None),
        ("2027-01-10 18:59", None),
        ("2027-01-10 19:00", 2),  # The new week has begun.
    ],
)
def test_the_limit_is_lifted_just_before_the_weekly_reset(now, limit):
    assert parse().task_limit(at(now)) == limit


def test_the_limit_can_always_or_never_apply():
    assert parse(unlimited_nights=0).task_limit(at("2027-01-10 18:59")) == 2
    assert parse(unlimited_nights=7).task_limit(at("2027-01-10 19:00")) is None


def test_a_computer_without_time_zones_is_not_the_settings_mistake(monkeypatch):
    def nothing(name):
        raise ZoneInfoNotFoundError(name)

    monkeypatch.setattr(schedule, "ZoneInfo", nothing)
    monkeypatch.setattr(schedule, "available_timezones", set)
    with pytest.raises(SettingsError, match="pip install tzdata") as error:
        parse()
    assert "must be a name" not in str(error.value)


@pytest.mark.parametrize(
    "name, value",
    [
        ("timezone", "Mars/Base"),
        ("timezone", 5),
        ("timezone", ""),
        ("start", "11pm"),
        ("end", 7),
        ("end", "23:00"),
        ("weekly_reset_day", "sunday"),
        ("tasks_per_night", True),
        ("tasks_per_night", -1),
        ("unlimited_nights", 8),
        ("tasks_at_once", 0),
        ("tasks_at_once", 4),
        ("tasks_at_once", True),
        ("typo", 1),
    ],
)
def test_a_wrong_setting_is_reported(name, value):
    with pytest.raises(SettingsError, match=name):
        parse(**{name: value})


def test_a_missing_setting_is_reported():
    with pytest.raises(SettingsError, match="timezone is required"):
        schedule.parse({})


def test_load_reads_the_file(tmp_path):
    lines = [f"{key} = {value!r}" for key, value in SETTINGS.items()]
    (tmp_path / "schedule.toml").write_text("\n".join(lines))
    assert schedule.load(tmp_path) == parse()


def test_load_reports_a_missing_or_broken_file(tmp_path):
    with pytest.raises(SettingsError, match="no schedule.toml"):
        schedule.load(tmp_path)
    (tmp_path / "schedule.toml").write_text("start =")
    with pytest.raises(SettingsError, match="not valid TOML"):
        schedule.load(tmp_path)


def test_nonstop_ends_by_itself():
    hours = parse(nonstop_until=date(2027, 1, 5))
    for now in ("2027-01-04 12:00", "2027-01-05 23:59"):
        assert hours.night_start(at(now)) is not None
        assert hours.task_limit(at(now)) is None
    # The next day, the normal hours and limit count again.
    assert hours.night_start(at("2027-01-06 02:00")) == at("2027-01-05 23:00")
    assert hours.task_limit(at("2027-01-06 02:00")) == 2
    assert hours.night_start(at("2027-01-06 12:00")) is None


def test_the_nonstop_day_ends_in_the_schedules_time_zone():
    hours = parse(nonstop_until=date(2027, 1, 5))
    in_utc = datetime(2027, 1, 6, 4, 59, tzinfo=ZoneInfo("UTC"))  # Still the 5th.
    assert hours.is_nonstop(in_utc)
    assert not hours.is_nonstop(in_utc.replace(hour=5))


@pytest.mark.parametrize("value", ["2027-01-05", datetime(2027, 1, 5), True, 5])
def test_nonstop_needs_a_plain_date(value):
    with pytest.raises(SettingsError) as error:
        parse(nonstop_until=value)
    assert "nonstop_until" in error.value.problems[0]
