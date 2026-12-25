"""Shows when the factory may work next, in plain words."""

from datetime import datetime, timedelta

from software_factory.schedule import DAYS, Schedule

NIGHTS = 7


def text(hours: Schedule, now: datetime) -> str:
    """The next nights, one per line, after a line about now if it is one."""
    lines = [_line(hours, start) for start in _next_starts(hours, now)]
    if hours.is_nonstop(now):
        lines.insert(0, f"Working around the clock through {hours.nonstop_until}.")
    elif hours.night_start(now) is not None:
        lines.insert(0, f"Within working hours now, until {hours.end:%H:%M}.")
    return "\n".join(lines)


def _next_starts(hours: Schedule, now: datetime) -> list[datetime]:
    """Step by date, because a day isn't 24 hours when the clocks change."""
    local = now.astimezone(hours.timezone)
    today = datetime.combine(local.date(), hours.start, hours.timezone)
    is_underway = today <= local or hours.is_nonstop(now)
    first = local.date() + timedelta(days=int(is_underway))
    dates = [first + timedelta(days=days) for days in range(NIGHTS)]
    return [datetime.combine(date, hours.start, hours.timezone) for date in dates]


def _line(hours: Schedule, start: datetime) -> str:
    night = f"{DAYS[start.weekday()]} {start.date()}"
    clocks = f"{hours.start:%H:%M} to {hours.end:%H:%M} {hours.timezone}"
    if hours.is_nonstop(start):
        clocks = f"all day {hours.timezone}"
    return f"{night}, {clocks}, {_limit(hours.task_limit(start))}"


def _limit(limit: int | None) -> str:
    if limit is None:
        return "no limit"
    return "1 task" if limit == 1 else f"{limit} tasks"
