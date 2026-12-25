"""Turns the run log into one web page that works without internet."""

from collections import Counter
from datetime import date, timedelta, tzinfo
from html import escape
from itertools import dropwhile

from software_factory import report, runlog
from software_factory.runlog import Entry

MAX_DAYS = 30
NONE_YET = "None yet"

STYLE = """\
:root {
  color-scheme: light dark;
  --background: #ffffff;
  --text: #1f2933;
  --quiet: #52606d;
  --border: #d5dae1;
  --accent: #1d4ed8;
}

@media (prefers-color-scheme: dark) {
  :root {
    --background: #12161c;
    --text: #e6e9ee;
    --quiet: #a8b3c1;
    --border: #374151;
    --accent: #93c5fd;
  }
}

* {
  box-sizing: border-box;
}

body {
  margin: 0;
  background: var(--background);
  color: var(--text);
  font: 1rem/1.5 system-ui, sans-serif;
}

main {
  max-width: 60rem;
  margin: 0 auto;
  padding: 1.5rem 1rem;
  overflow-wrap: anywhere;
}

h1 {
  margin: 0;
  line-height: 1.2;
}

h2 {
  margin: 2rem 0 0.5rem;
  font-size: 1.25rem;
}

p {
  margin: 0.5rem 0;
}

.quiet,
dt,
th {
  color: var(--quiet);
  font-size: 0.875rem;
}

.numbers {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(9.5rem, 1fr));
  gap: 0.75rem;
  margin: 1.5rem 0 0;
}

.numbers div {
  padding: 0.75rem;
  border: 1px solid var(--border);
  border-radius: 0.5rem;
}

dd {
  margin: 0;
}

.number {
  font-size: 1.5rem;
  font-weight: 600;
}

table {
  width: 100%;
  border-collapse: collapse;
  font-variant-numeric: tabular-nums;
}

th,
td {
  padding: 0.375rem 1rem 0.375rem 0;
  text-align: left;
  white-space: nowrap;
}

.scroll {
  overflow-x: auto;
}

.scroll th,
.scroll td {
  border-bottom: 1px solid var(--border);
}

.chart th:first-child {
  width: 1%;
}

.chart td {
  padding-right: 0;
}

.day {
  display: flex;
  align-items: center;
}

.count {
  flex: none;
  min-width: 2.5rem;
}

.track {
  flex: 1;
}

.bar {
  display: block;
  height: 1rem;
  border-radius: 0 0.25rem 0.25rem 0;
  background: var(--accent);
}

:focus-visible {
  outline: 3px solid var(--accent);
  outline-offset: 2px;
}
"""

HEAD = f"""\
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" \
content="default-src 'none'; style-src 'unsafe-inline'">
<title>Factory dashboard</title>
<style>
{STYLE}</style>
</head>
<body>
<main>
<h1>Factory dashboard</h1>"""
FOOT = "</main>\n</body>\n</html>\n"


def page(entries: list[Entry], timezone: tzinfo) -> str:
    """The whole HTML file. Days and times are in the time zone."""
    by_task = report.group_by_task(entries)
    if not by_task:
        return "\n".join([HEAD, "<p>The run log is empty.</p>", FOOT])
    parts = [
        HEAD,
        f'<p class="quiet">Times are in {_safe(timezone)}.</p>',
        _numbers(by_task),
        "<h2>Finished tasks per day</h2>",
        '<p class="quiet">A task is finished when it has a pull request.</p>',
        _chart(_finished_per_day(by_task, timezone)),
        '<h2 id="tasks">Tasks</h2>',
        _tasks(entries, by_task, timezone),
        FOOT,
    ]
    return "\n".join(parts)


def approved_at_first_review(entries: list[Entry]) -> bool | None:
    """Whether one task's first review approved it, or None if nobody can tell.

    The log has no verdicts, so this works it out from the step after the review:
    publishing means approved, and anything else means that changes were needed.
    A review that was cut off or still runs doesn't count, so the next one does.
    """
    events = [entry.event for entry in entries]
    for position, event in enumerate(events, start=1):
        after = events[position:]
        if event != "review" or not after or after[0] == runlog.START:
            continue
        if after[0] not in ("publish", "pull-request"):
            return False
        # Publishing a branch for a task that goes back to the owner isn't approval.
        later = next(dropwhile(lambda e: e == "publish", after), None)
        return later != "needs-owner"
    return None


def _safe(value: object) -> str:
    """Text for the page. The log's values can have any type."""
    return escape(str(value))


def _numbers(by_task: dict[int, list[Entry]]) -> str:
    results = [report.result(entries) for entries in by_task.values()]
    average = report.average_minutes(by_task)
    verdicts = [approved_at_first_review(entries) for entries in by_task.values()]
    approved, known = verdicts.count(True), len(verdicts) - verdicts.count(None)
    share, note = NONE_YET, ""
    if known:
        share = f"{round(100 * approved / known)}%"
        note = f"{approved} of {known} reviewed tasks"
    parts = [
        _number("Pull request", results.count("pull-request")),
        _number("Back to the owner", results.count("needs-owner")),
        _number("Unfinished", results.count(report.UNFINISHED)),
        _number(
            "Average working time with a pull request",
            NONE_YET if average is None else f"{average} min",
        ),
        _number("Approved at the first review", share, note),
    ]
    return "\n".join(['<dl class="numbers">', *parts, "</dl>"])


def _number(label: str, value: object, note: str = "") -> str:
    below = f'<dd class="quiet">{note}</dd>' if note else ""
    return f'<div><dt>{label}</dt><dd class="number">{value}</dd>{below}</div>'


def _finished_per_day(
    by_task: dict[int, list[Entry]], timezone: tzinfo
) -> Counter[date]:
    return Counter(
        entries[-1].at.astimezone(timezone).date()
        for entries in by_task.values()
        if report.result(entries) == "pull-request"
    )


def _chart(finished: Counter[date]) -> str:
    """A table with a bar in each row, so that the numbers are text as well."""
    if not finished:
        return "<p>No task is finished yet.</p>"
    last = max(finished)
    count = min((last - min(finished)).days + 1, MAX_DAYS)
    days = [last - timedelta(days=n) for n in range(count)]
    busiest = max(finished[day] for day in days)
    parts = [
        '<table class="chart">',
        '<thead><tr><th scope="col">Day</th><th scope="col">Tasks</th></tr></thead>',
        "<tbody>",
        *(_day(day, finished[day], busiest) for day in days),
        "</tbody>",
        "</table>",
    ]
    older = finished.total() - sum(finished[day] for day in days)
    if older:
        tasks = "1 task" if older == 1 else f"{older} tasks"
        note = f"Only the last {MAX_DAYS} days are shown. {tasks} finished earlier."
        parts.append(f'<p class="quiet">{note}</p>')
    return "\n".join(parts)


def _day(day: date, count: int, busiest: int) -> str:
    width = round(100 * count / busiest)
    bar = f'<span class="bar" style="width: {width}%"></span>'
    return (
        f'<tr><th scope="row">{day}</th><td><div class="day">'
        f'<span class="count">{count}</span><span class="track">{bar}</span>'
        "</div></td></tr>"
    )


def _tasks(
    entries: list[Entry], by_task: dict[int, list[Entry]], timezone: tzinfo
) -> str:
    # A dict keeps the first place of each task, which is its newest entry here.
    newest_first = dict.fromkeys(e.task for e in reversed(entries) if e.task)
    names = (
        "Task",
        "Result",
        "Working time",
        "Runs",
        "Reviews",
        "Last step",
        "Last activity",
    )
    header = "".join(f'<th scope="col">{name}</th>' for name in names)
    parts = [
        '<div class="scroll" tabindex="0" role="region" aria-labelledby="tasks">',
        "<table>",
        f"<thead><tr>{header}</tr></thead>",
        "<tbody>",
        *(_task(task, by_task[task], timezone) for task in newest_first),
        "</tbody>",
        "</table>",
        "</div>",
    ]
    return "\n".join(parts)


def _task(task: int, entries: list[Entry], timezone: tzinfo) -> str:
    last = entries[-1]
    cells = (
        report.result(entries),
        f"{report.minutes(report.working_time(entries))} min",
        len({entry.run for entry in entries}),
        sum(entry.event == "review" for entry in entries),
        last.event,
        f"{last.at.astimezone(timezone):%Y-%m-%d %H:%M}",
    )
    columns = "".join(f"<td>{_safe(cell)}</td>" for cell in cells)
    return f'<tr><th scope="row">#{_safe(task)}</th>{columns}</tr>'
