"""Decides when the factory may start work, from schedule.toml."""

import tomllib
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo, available_timezones

from software_factory.settings import SettingsError

FILENAME = "schedule.toml"
DAYS = (
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
)
KEYS = {
    "timezone",
    "start",
    "end",
    "weekly_reset_day",
    "weekly_reset_time",
    "tasks_per_night",
    "unlimited_nights",
}
OPTIONAL = {"nonstop_until", "tasks_at_once"}


@dataclass(frozen=True)
class Schedule:
    timezone: ZoneInfo
    start: time
    end: time
    weekly_reset_day: int  # Monday is 0.
    weekly_reset_time: time
    tasks_per_night: int
    unlimited_nights: int
    nonstop_until: date | None = None  # The last day of working around the clock.
    tasks_at_once: int = 1  # In one run, on parts of the project that don't overlap.

    def is_nonstop(self, now: datetime) -> bool:
        """Whether the hours and the nightly limit are off for now."""
        today = now.astimezone(self.timezone).date()
        return self.nonstop_until is not None and today <= self.nonstop_until

    def night_start(self, now: datetime) -> datetime | None:
        """When the current night began, or None outside working hours."""
        local = now.astimezone(self.timezone)
        if self.is_nonstop(now):
            return self._at(local, time.min, 0)
        for days_ago in (0, 1):  # A night can begin before midnight.
            opened = self._at(local, self.start, -days_ago)
            closes_next_day = self.end <= self.start
            closes = self._at(opened, self.end, int(closes_next_day))
            if opened <= local < closes:
                return opened
        return None

    def task_limit(self, now: datetime) -> int | None:
        """How many tasks may start tonight. None means no limit."""
        if self.is_nonstop(now):
            return None
        local = now.astimezone(self.timezone)
        days_left = (self.weekly_reset_day - local.weekday()) % 7
        reset = self._at(local, self.weekly_reset_time, days_left)
        if reset <= local:
            reset = self._at(local, self.weekly_reset_time, days_left + 7)
        is_near = local >= self._at(
            reset, self.weekly_reset_time, -self.unlimited_nights
        )
        return None if is_near else self.tasks_per_night

    def _at(self, day: datetime, clock: time, days_later: int) -> datetime:
        date = day.date() + timedelta(days=days_later)
        return datetime.combine(date, clock, self.timezone)


def load(root: Path) -> Schedule:
    try:
        data = tomllib.loads((root / FILENAME).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise SettingsError([f"no {FILENAME} in {root}"]) from None
    except (UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        raise SettingsError([f"{FILENAME} is not valid TOML: {error}"]) from None
    return parse(data)


def parse(data: dict) -> Schedule:
    problems = [
        f"unknown setting: {key}" for key in sorted(data.keys() - KEYS - OPTIONAL)
    ]
    problems += [f"{key} is required" for key in sorted(KEYS - data.keys())]
    if problems:
        raise SettingsError(problems)

    try:
        timezone = ZoneInfo(data["timezone"])
    except (OSError, TypeError, ValueError, LookupError):
        if available_timezones():
            problems.append('timezone must be a name such as "America/New_York"')
        else:  # Usual on Windows, where Python brings none.
            problems.append(
                "this computer has no list of time zones for Python, so timezone "
                "can't be read; run: pip install tzdata"
            )

    clocks = {}
    for key in ("start", "end", "weekly_reset_time"):
        try:
            clocks[key] = datetime.strptime(data[key], "%H:%M").time()
        except (TypeError, ValueError):
            problems.append(f'{key} must be a 24-hour time such as "23:30"')
    if "start" in clocks and clocks["start"] == clocks.get("end"):
        problems.append("start and end must be different")

    if data["weekly_reset_day"] not in DAYS:
        problems.append(f"weekly_reset_day must be one of {', '.join(DAYS)}")
    # In Python, True counts as an int, so rule it out by type.
    if type(data["tasks_per_night"]) is not int or data["tasks_per_night"] < 0:
        problems.append("tasks_per_night must be a whole number, 0 or more")
    nights = data["unlimited_nights"]
    if type(nights) is not int or not 0 <= nights <= 7:
        problems.append("unlimited_nights must be a whole number from 0 to 7")
    nonstop_until = data.get("nonstop_until")
    # A TOML date with a time also counts as a date, so rule it out by type.
    if nonstop_until is not None and type(nonstop_until) is not date:
        problems.append("nonstop_until must be a date without quotes: 2026-12-31")

    at_once = data.get("tasks_at_once", 1)
    if type(at_once) is not int or at_once not in (1, 2, 3):
        problems.append("tasks_at_once must be 1, 2 or 3")

    if problems:
        raise SettingsError(problems)
    return Schedule(
        timezone=timezone,
        start=clocks["start"],
        end=clocks["end"],
        weekly_reset_day=DAYS.index(data["weekly_reset_day"]),
        weekly_reset_time=clocks["weekly_reset_time"],
        tasks_per_night=data["tasks_per_night"],
        unlimited_nights=nights,
        nonstop_until=nonstop_until,
        tasks_at_once=at_once,
    )
