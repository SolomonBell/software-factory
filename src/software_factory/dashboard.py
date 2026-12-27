"""Turns the run log, scores, first tries and pull requests into one web page.

The page is about one project or about all of them. It works without internet. It fits
on phones from 320 pixels wide, where only the table of all tasks scrolls sideways.
"""

from collections import Counter
from collections.abc import Sequence
from datetime import date, timedelta, tzinfo
from html import escape
from itertools import dropwhile

from software_factory import lessons, report, runlog
from software_factory.projects import Project
from software_factory.pulls import Pull
from software_factory.runlog import Entry
from software_factory.scores import Run, Scores, Version

MAX_DAYS = 30
MAX_WEEKS = 26  # Half a year.
NONE_YET = "None yet"
NO_SCORES = Scores()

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

/* A narrow column, so that the bars get the rest of the room. */
.chart .between {
  width: 1%;
  padding-right: 1rem;
}

.mistakes th,
.mistakes td {
  vertical-align: top;
}

.mistakes td:last-child {
  width: 100%;
  padding-right: 0;
  white-space: normal;
}

.day {
  display: flex;
  align-items: center;
}

.count {
  flex: none;
  min-width: 2.5rem;
}

.count.wide {
  min-width: 4.5rem;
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

/* Without this, the page is too wide for the narrowest phones. It must stay last,
   so that it wins over the rules above. */
@media (max-width: 30rem) {
  .chart thead th,
  .mistakes thead th {
    overflow-wrap: break-word;
    vertical-align: bottom;
    white-space: normal;
  }

  .chart th,
  .chart .between,
  .mistakes th,
  .mistakes td:not(:last-child) {
    padding-right: 0.5rem;
  }

  .chart .between {
    font-size: 0.875rem;
  }

  .day {
    flex-wrap: wrap;
  }

  .count.wide,
  .count.wide + .track {
    flex-basis: 100%;
  }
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

# Only for the page about every project, which has one more level of headings.
ALL_STYLE = """
h2 {
  font-size: 1.5rem;
}

h3 {
  margin: 1.5rem 0 0.5rem;
  font-size: 1.2rem;
}

h4 {
  margin: 1rem 0 0.5rem;
  font-size: 1rem;
}
"""
HEAD_OF_ALL = HEAD.replace("</style>", f"{ALL_STYLE}</style>")


def page(
    entries: list[Entry],
    timezone: tzinfo,
    scores: Scores = NO_SCORES,
    *,
    pulls: list[Pull] | None = None,
    first_tries: Sequence[Version] = (),
) -> str:
    """The whole HTML file. The log's days and times are in the time zone.

    Without pulls, the page has no section about pull requests, and without first
    tries, it has none about those.
    """
    by_task = report.group_by_task(entries)
    times = _times(timezone)
    if by_task:
        log = [times, *_work(entries, by_task, timezone, pulls)]
    else:
        section = [] if pulls is None else [_pulls(pulls, timezone)]
        # The weeks depend on the time zone, so say which one it is.
        zone = [times] if any(pull.merged_at for pull in pulls or []) else []
        log = [*zone, "<p>The run log is empty.</p>", *section]
    tries = [_first_tries(first_tries)] if first_tries else []
    return "\n".join([HEAD, *log, _benchmark(scores), *tries, FOOT])


def page_of_all(
    listed: list[Project],
    log: list[Entry],
    timezone: tzinfo,
    scores: Scores = NO_SCORES,
    *,
    pulls: dict[str, list[Pull]] | None = None,
    first_tries: Sequence[Version] = (),
) -> str:
    """The whole HTML file about every project in the list, in its order.

    log is the whole run log. pulls has the pull requests by the project's name in
    lower case. A project that is missing there has no section about them.
    Paused means that projects.toml says so. A pause issue on GitHub isn't known here.
    """
    pulls = pulls or {}
    cards, parts = [], []
    for number, project in enumerate(listed, start=1):
        # Split by project before grouping by task, as numbers repeat.
        entries = runlog.of(log, None if project.home else project.name)
        found = pulls.get(project.name.lower())
        cards.append(_card(project, entries, timezone, has_pulls=bool(found)))
        parts.append(_part(number, project, entries, timezone, found))
    overview = ["<h2>Overview</h2>", '<dl class="numbers">', *cards, "</dl>"]
    tries = [_first_tries(first_tries)] if first_tries else []
    shared = [_benchmark(scores), *tries]
    return "\n".join([HEAD_OF_ALL, _times(timezone), *overview, *parts, *shared, FOOT])


def _card(
    project: Project, entries: list[Entry], timezone: tzinfo, *, has_pulls: bool
) -> str:
    """One project in the overview."""
    facts = ["Paused"] if project.paused else []
    by_task = report.group_by_task(entries)
    if by_task:
        count = _results(by_task).count("pull-request")
        approved, known = _first_reviews(by_task)
        share = "First tries approved: none yet"
        if known:
            share = (
                f"{_percent(approved, known)} of first tries approved "
                f"({approved} of {known} reviewed tasks)"
            )
        last = max(entry.at for entry in entries if entry.task)
        facts += [
            f"{count} {'task' if count == 1 else 'tasks'} with a pull request",
            share,
            f"Last worked on {last.astimezone(timezone).date()}",
        ]
    else:
        # A pull request is work, even if the log doesn't know about it.
        facts.append("No work in the run log" if has_pulls else "No work yet")
    values = "".join(f"<dd>{fact}</dd>" for fact in facts)
    return f"<div><dt>{_safe(project.name)}</dt>{values}</div>"


def _part(
    number: int,
    project: Project,
    entries: list[Entry],
    timezone: tzinfo,
    pulls: list[Pull] | None,
) -> str:
    """One project's part, with what the page of one project shows about it."""
    name = f"project-{number}"
    by_task = report.group_by_task(entries)
    if by_task or pulls:
        content = ["<p>This project is paused.</p>"] if project.paused else []
        if by_task:
            tasks = f"tasks-{number}"
            named_by = f"{name} {tasks}"
            content += _work(entries, by_task, timezone, pulls, 3, tasks, named_by)
        else:
            content.append("<p>The run log is empty for this project.</p>")
            content.append(_pulls(pulls, timezone, 3))
    else:
        content = [f"<p>{'Paused. ' if project.paused else ''}No work yet.</p>"]
    heading = f'<h2 id="{name}">{_safe(project.name)}</h2>'
    start = f'<section aria-labelledby="{name}">'
    return "\n".join([start, heading, *content, "</section>"])


def _times(timezone: tzinfo) -> str:
    return f'<p class="quiet">Times are in {_safe(timezone)}.</p>'


def _work(
    entries: list[Entry],
    by_task: dict[int, list[Entry]],
    timezone: tzinfo,
    pulls: list[Pull] | None,
    level: int = 2,
    tasks_id: str = "tasks",
    named_by: str = "tasks",
) -> list[str]:
    """Everything about one project's work. level is the one of its headings.

    named_by has the ids of the headings that name the table of tasks.
    """
    return [
        _numbers(by_task),
        f"<h{level}>Finished tasks per day</h{level}>",
        '<p class="quiet">A task is finished when it has a pull request.</p>',
        _chart(_finished_per_day(by_task, timezone)),
        _step_times(by_task, level),
        _mistakes(by_task, level),
        *([] if pulls is None else [_pulls(pulls, timezone, level)]),
        f'<h{level} id="{tasks_id}">Tasks</h{level}>',
        _tasks(entries, by_task, timezone, named_by),
    ]


def approved_at_first_review(entries: list[Entry]) -> bool | None:
    """Whether one task's first review approved it, or None if nobody can tell.

    The log doesn't store an approval, and older logs don't say that work was sent back.
    So this works it out from the step after the review:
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


def _results(by_task: dict[int, list[Entry]]) -> list[str]:
    return [report.result(entries) for entries in by_task.values()]


def _first_reviews(by_task: dict[int, list[Entry]]) -> tuple[int, int]:
    """How many tasks the first review approved, and of how many that is known."""
    verdicts = [approved_at_first_review(entries) for entries in by_task.values()]
    return verdicts.count(True), len(verdicts) - verdicts.count(None)


def _percent(part: int, whole: int) -> str:
    return f"{round(100 * part / whole)}%"


def _numbers(by_task: dict[int, list[Entry]]) -> str:
    results = _results(by_task)
    average = report.average_minutes(by_task)
    approved, known = _first_reviews(by_task)
    share, note = NONE_YET, ""
    if known:
        share = _percent(approved, known)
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
    if not finished:
        return "<p>No task is finished yet.</p>"
    table, older = _table(finished, 1, MAX_DAYS, ("Day", "Tasks"))
    if older:
        tasks = "1 task" if older == 1 else f"{older} tasks"
        note = f"Only the last {MAX_DAYS} days are shown. {tasks} finished earlier."
        table += f'\n<p class="quiet">{note}</p>'
    return table


def _table(
    counts: Counter[date], step: int, limit: int, names: tuple[str, str]
) -> tuple[str, int]:
    """A table with a bar in each row, so that the numbers are text as well.

    The rows are step days apart, newest first. Also returns how much of the
    total is older than the last row that fits in the limit.
    """
    last = max(counts)
    size = min((last - min(counts)).days // step + 1, limit)
    days = [last - timedelta(days=step * n) for n in range(size)]
    busiest = max(counts[day] for day in days)
    rows = [_row(day, counts[day], round(100 * counts[day] / busiest)) for day in days]
    older = counts.total() - sum(counts[day] for day in days)
    return _bar_table(names, rows), older


def _step_times(by_task: dict[int, list[Entry]], level: int) -> str:
    """The section about which step takes the time.

    The numbers are rounded in the same way as in the report, so that they agree.
    """
    heading = f"<h{level}>Time per step</h{level}>"
    times = report.step_times(by_task)
    total = sum(times.values(), timedelta())
    if not total:
        return f"{heading}\n<p>No working time is in the log yet.</p>"
    whole = report.minutes(total)
    amounts = report._split(whole, list(times.values()))
    shares = report._split(100, list(times.values()))
    note = (
        f"Total working time {whole} min. This is time, not Claude usage. Tasks "
        "that were built at the same time each count in full."
    )
    rows = [
        _row(step.capitalize(), f"{share}%", share, between=f"{amount} min")
        for step, amount, share in zip(times, amounts, shares, strict=True)
    ]
    table = _bar_table(("Step", "Working time", "Share"), rows)
    return "\n".join([heading, f'<p class="quiet">{note}</p>', table])


def _mistakes(by_task: dict[int, list[Entry]], level: int) -> str:
    """The section about the kinds of mistakes that the reviewer found.

    It shows only the kinds and what they mean, never the text from the log.
    """
    heading = f"<h{level}>Mistakes found in reviews</h{level}>"
    tasks = Counter(
        kind for entries in by_task.values() for kind in _kinds_of_mistakes(entries)
    )
    if not tasks:
        return f"{heading}\n<p>The log has no reasons from the reviewer yet.</p>"
    note = (
        "A task counts once for each kind. Older logs don't say why work was sent "
        "back, so there may have been more."
    )
    names = ("Kind", "Tasks", "What it means")
    header = "".join(f'<th scope="col">{name}</th>' for name in names)
    rows = [
        f'<tr><th scope="row">{_safe(kind)}</th><td>{tasks[kind]}</td>'
        f"<td>{_safe(lessons.KINDS[kind])}</td></tr>"
        for kind in sorted(tasks, key=lambda kind: (-tasks[kind], kind))
    ]
    parts = [
        heading,
        f'<p class="quiet">{note}</p>',
        '<table class="mistakes">',
        f"<thead><tr>{header}</tr></thead>",
        "<tbody>",
        *rows,
        "</tbody>",
        "</table>",
    ]
    return "\n".join(parts)


def _kinds_of_mistakes(entries: list[Entry]) -> set[str]:
    """The kinds in one task's reasons. An unknown kind counts as "other"."""
    kinds = (why.partition(": ")[0] for entry in entries for why in entry.why)
    return {kind if kind in lessons.KINDS else "other" for kind in kinds}


def _pulls(pulls: list[Pull], timezone: tzinfo, level: int = 2) -> str:
    """The section about how many of the factory's pull requests get merged."""
    parts = [
        f"<h{level}>Pull requests</h{level}>",
        '<p class="quiet">These are the pull requests from claude/factory- branches '
        "in the list that was given.</p>",
        _pull_numbers(pulls),
        f"<h{level + 1}>Merged per week</h{level + 1}>",
        _weeks(_merged_per_week(pulls, timezone)),
    ]
    return "\n".join(parts)


def _pull_numbers(pulls: list[Pull]) -> str:
    """The counts, and the share merged of those that aren't open. Drafts are open."""
    merged = sum(pull.merged_at is not None for pull in pulls)
    still_open = sum(pull.is_open for pull in pulls)
    finished = len(pulls) - still_open
    share, note = NONE_YET, ""
    if finished:
        share = _percent(merged, finished)
        note = f"{merged} of {finished} finished pull requests"
    parts = [
        _number("Merged", merged),
        _number("Closed without merging", finished - merged),
        _number("Still open", still_open),
        _number("Share merged", share, note),
    ]
    return "\n".join(['<dl class="numbers">', *parts, "</dl>"])


def _merged_per_week(pulls: list[Pull], timezone: tzinfo) -> Counter[date]:
    """Counts by the Monday that starts each week."""
    days = (p.merged_at.astimezone(timezone).date() for p in pulls if p.merged_at)
    return Counter(day - timedelta(days=day.weekday()) for day in days)


def _weeks(merged: Counter[date]) -> str:
    if not merged:
        return "<p>No pull request is merged yet.</p>"
    table, older = _table(merged, 7, MAX_WEEKS, ("Week from", "Merged"))
    if older:
        were = "1 pull request was" if older == 1 else f"{older} pull requests were"
        note = f"Only the last {MAX_WEEKS} weeks are shown. {were} merged earlier."
        table += f'\n<p class="quiet">{note}</p>'
    return table


def _benchmark(scores: Scores) -> str:
    parts = ["<h2>Benchmark score</h2>"]
    if scores.finished:
        note = (
            "A task is solved when its hidden checks and the project's tests pass "
            "and no protected file changed. Dates are in UTC."
        )
        rows = [_score(run) for run in reversed(scores.finished)]
        parts.append(f'<p class="quiet">{note}</p>')
        parts.append(_bar_table(("Date", "Tasks solved"), rows))
        if any(run.old_tasks for run in scores.finished):
            note = "Runs with an older list of tasks can't be compared with the others."
            parts.append(f'<p class="quiet">{note}</p>')
    elif not scores.unfinished and not scores.unclear:
        parts.append("<p>The benchmark hasn't been run yet.</p>")
    if scores.unfinished:
        start, end = "1 run isn't", "It is"
        if scores.unfinished > 1:
            start, end = f"{scores.unfinished} runs aren't", "They are"
        note = f"{start} finished, because some tasks have no result. {end} left out."
        parts.append(f'<p class="quiet">{note}</p>')
    if scores.unclear:
        start, end = "1 run", "It is"
        if scores.unclear > 1:
            start, end = f"{scores.unclear} runs", "They are"
        note = (
            f"{start} may not be finished. This copy of the project lacks the history "
            f"to check it. {end} left out."
        )
        parts.append(f'<p class="quiet">{note}</p>')
    return "\n".join(parts)


def _score(run: Run) -> str:
    # A full bar always means that every task was solved.
    width = round(100 * run.solved / run.total)
    solved = f"{run.solved} of {run.total}"
    # Next to the count, the note would push this row's bar out of line.
    label = f"{run.date}<br>(older tasks)" if run.old_tasks else run.date
    return _row(label, solved, width, "count wide")


def _first_tries(versions: Sequence[Version]) -> str:
    note = (
        "This is what a lighter model got right before anyone reviewed its work, for "
        "each version of the builder's instructions, so it can't be compared with the "
        "benchmark score. Compare only rows of the same model. A small difference "
        "between versions can be luck."
    )
    names = ("Version", "Last result (UTC)", "Tasks solved")
    parts = [
        "<h2>First tries of the builder</h2>",
        f'<p class="quiet">{note}</p>',
        _bar_table(names, [_version(version) for version in versions]),
    ]
    return "\n".join(parts)


def _version(version: Version) -> str:
    width = round(100 * version.solved / version.total)
    solved = f"{version.solved} of {version.total}"
    label = f"{_safe(version.commit)}<br>({version.model})"
    return _row(label, solved, width, "count wide", between=version.date)


def _bar_table(names: tuple[str, ...], rows: list[str]) -> str:
    header = "".join(f'<th scope="col">{name}</th>' for name in names)
    parts = [
        '<table class="chart">',
        f"<thead><tr>{header}</tr></thead>",
        "<tbody>",
        *rows,
        "</tbody>",
        "</table>",
    ]
    return "\n".join(parts)


def _row(
    label: object,
    value: object,
    width: int,
    kind: str = "count",
    *,
    between: object | None = None,
) -> str:
    bar = f'<span class="bar" style="width: {width}%"></span>'
    middle = "" if between is None else f'<td class="between">{between}</td>'
    return (
        f'<tr><th scope="row">{label}</th>{middle}<td><div class="day">'
        f'<span class="{kind}">{value}</span><span class="track">{bar}</span>'
        "</div></td></tr>"
    )


def _tasks(
    entries: list[Entry],
    by_task: dict[int, list[Entry]],
    timezone: tzinfo,
    named_by: str,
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
        f'<div class="scroll" tabindex="0" role="region" aria-labelledby="{named_by}">',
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
