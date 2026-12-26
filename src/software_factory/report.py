"""Turns the run log into a table that people can read."""

from collections import defaultdict
from datetime import datetime, timedelta
from itertools import pairwise

from software_factory import runlog
from software_factory.runlog import Entry

HEADER = [
    "| Task | Result | Working time | Runs | Reviews |",
    "| --- | --- | --- | --- | --- |",
]
UNFINISHED = "unfinished"
# The steps whose time is shown by itself. All other working time is "other".
TIMED_STEPS = ("plan", "build", "check", "review")


def text(entries: list[Entry]) -> str:
    """The table with totals below it."""
    by_task = group_by_task(entries)
    if not by_task:
        return table(entries)
    totals = [*_step_line(by_task), *_totals(by_task), *_pace_lines(entries)]
    return "\n".join([table(entries), "", *totals])


def table(entries: list[Entry]) -> str:
    by_task = group_by_task(entries)
    if not by_task:
        return "The run log is empty."
    return "\n".join(HEADER + [_row(n, by_task[n]) for n in sorted(by_task)])


def group_by_task(entries: list[Entry]) -> dict[int, list[Entry]]:
    by_task = defaultdict(list)
    for entry in entries:
        if entry.task:
            by_task[entry.task].append(entry)
    return by_task


def step_times(by_task: dict[int, list[Entry]]) -> dict[str, timedelta]:
    """The working time of all tasks, split into the steps and "other".

    A step lasts until the next entry of the same task in the same run, so the parts
    add up to the working time.
    """
    times = dict.fromkeys((*TIMED_STEPS, "other"), timedelta())
    for entries in by_task.values():
        runs = defaultdict(list)
        for entry in entries:
            runs[entry.run].append(entry)
        for run in runs.values():
            for entry, after in pairwise(sorted(run, key=lambda e: e.at)):
                step = entry.event if entry.event in TIMED_STEPS else "other"
                times[step] += after.at - entry.at
    return times


def _step_line(by_task: dict[int, list[Entry]]) -> list[str]:
    """The line that says which step takes the time, if any time was taken."""
    times = step_times(by_task)
    total = sum(times.values(), timedelta())
    if not total:
        return []
    whole = minutes(total)
    amounts = _split(whole, list(times.values()))
    shares = _split(100, list(times.values()))
    parts = ", ".join(
        f"{step} {amount} min ({share}%)"
        for step, amount, share in zip(times, amounts, shares, strict=True)
    )
    return [f"Total working time {whole} min: {parts}"]


def _split(whole: int, parts: list[timedelta]) -> list[int]:
    """Share a whole number out by the size of the parts, so it adds up exactly.

    What rounding down leaves over goes to the parts that lost the most, and on a tie
    to the earlier one.
    """
    total = sum(parts, timedelta())
    exact = [divmod(part * whole, total) for part in parts]
    shares = [share for share, _ in exact]
    lost_most = sorted(range(len(parts)), key=lambda i: exact[i][1], reverse=True)
    for i in lost_most[: whole - sum(shares)]:
        shares[i] += 1
    return shares


def _totals(by_task: dict[int, list[Entry]]) -> list[str]:
    results = [result(entries) for entries in by_task.values()]
    lines = [
        f"Pull request: {results.count('pull-request')}, "
        f"back to the owner: {results.count('needs-owner')}, "
        f"unfinished: {results.count(UNFINISHED)}"
    ]
    average = average_minutes(by_task)
    if average is not None:
        lines.append(f"Average working time with a pull request: {average} min")
    return lines


def average_minutes(by_task: dict[int, list[Entry]]) -> int | None:
    """The average working time of the tasks with a pull request, if there are any."""
    times = [working_time(e) for e in by_task.values() if result(e) == "pull-request"]
    return minutes(sum(times, timedelta()) / len(times)) if times else None


def _pace_lines(entries: list[Entry]) -> list[str]:
    """How many tasks fit in an hour of a run, going by the runs that finished one.

    Each run's time counts once, however many tasks it built at the same time.
    """
    runs = defaultdict(list)
    for entry in entries:
        runs[entry.run].append(entry)
    count = tasks = 0
    total = timedelta()
    for run in runs.values():
        by_task = group_by_task(run).values()
        finished = sum(result(e) == "pull-request" for e in by_task)
        if finished:
            count += 1
            tasks += finished
            times = [entry.at for entry in run]
            total += max(times) - min(times)
    if not count:
        return ["No run has finished a task yet, so what fits in an hour isn't known."]
    first = (
        f"Runs that finished a task: {count}, tasks finished: {tasks}, "
        f"average run from first to last entry: {minutes(total / count)} min"
    )
    if not minutes(total):
        return [
            first,
            "What fits in an hour isn't known yet, "
            "because these runs took less than a minute.",
        ]
    pace = tasks / (total / timedelta(hours=1))
    return [first, f"Tasks that fit in an hour of a run at that pace: about {pace:.1f}"]


def _row(number: int, entries: list[Entry]) -> str:
    runs = len({entry.run for entry in entries})
    reviews = sum(entry.event == "review" for entry in entries)
    time = minutes(working_time(entries))
    return f"| #{number} | {result(entries)} | {time} min | {runs} | {reviews} |"


def result(entries: list[Entry]) -> str:
    """The task's last event, if that is a result."""
    last = entries[-1].event
    return last if last in runlog.RESULTS else UNFINISHED


def minutes(time: timedelta) -> int:
    return round(time / timedelta(minutes=1))


def working_time(entries: list[Entry]) -> timedelta:
    """Add up each run by itself, so the wait between two runs doesn't count."""
    times = defaultdict(list)
    for entry in entries:
        times[entry.run].append(entry.at)
    return sum((max(t) - min(t) for t in times.values()), timedelta())


def recent_text(entries: list[Entry], days: int, now: datetime) -> str:
    """Like text, but only for tasks with an entry in the last days."""
    # Dividing works for any number of days; timedelta(days=days) can overflow.
    day = timedelta(days=1)
    recent = {e.task for e in entries if e.task and (now - e.at) / day <= days}
    if not recent:
        period = "day" if days == 1 else f"{days} days"
        return f"Nothing was worked on in the last {period}."
    # Entries without a task, such as stop, still belong to their run's time.
    return text([e for e in entries if not e.task or e.task in recent])
