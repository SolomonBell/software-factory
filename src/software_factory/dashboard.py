"""Decides what the dashboard page says about the run log, scores and pull requests.

That includes the builder's first tries. The page is about one project or about all of
them. It works without internet. It fits on phones from 320 pixels wide, where only the
table of all tasks scrolls sideways.
"""

from collections import Counter
from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta, tzinfo
from itertools import dropwhile

from software_factory import dashboard_html as html
from software_factory import lessons, queue, report, runlog
from software_factory.projects import Project
from software_factory.pulls import Pull
from software_factory.runlog import Entry
from software_factory.scores import Run, Scores, Version

MAX_DAYS = 30
MAX_WEEKS = 26  # Half a year.
NO_SCORES = Scores()


def page(
    entries: list[Entry],
    timezone: tzinfo,
    scores: Scores = NO_SCORES,
    *,
    full_log: list[Entry] | None = None,
    pulls: list[Pull] | None = None,
    first_tries: Sequence[Version] = (),
    now: datetime | None = None,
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
    status = _claim(entries if full_log is None else full_log, timezone, now)
    return "\n".join(
        [html.HEAD, status, *log, *_factory(scores, first_tries), html.FOOT]
    )


def page_of_all(
    listed: list[Project],
    log: list[Entry],
    timezone: tzinfo,
    scores: Scores = NO_SCORES,
    *,
    pulls: dict[str, list[Pull]] | None = None,
    first_tries: Sequence[Version] = (),
    now: datetime | None = None,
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
    overview = ["<h2>Overview</h2>", html.numbers(cards)]
    shared = _factory(scores, first_tries)
    return "\n".join(
        [
            html.HEAD_OF_ALL,
            _claim(log, timezone, now),
            _times(timezone),
            *overview,
            *parts,
            *shared,
            html.FOOT,
        ]
    )


def _factory(scores: Scores, first_tries: Sequence[Version]) -> list[str]:
    """The sections about the factory itself, at the end of both pages."""
    tries = [_first_tries(first_tries)] if first_tries else []
    return [_benchmark(scores), *tries]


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
                f"{html.percent(approved, known)} of first tries approved "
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
    return f"<div><dt>{html.safe(project.name)}</dt>{values}</div>"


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
    heading = f'<h2 id="{name}">{html.safe(project.name)}</h2>'
    start = f'<section aria-labelledby="{name}">'
    return "\n".join([start, heading, *content, "</section>"])


def _claim(log: list[Entry], zone: tzinfo, now: datetime | None) -> str:
    """A snapshot of the shared queue, independent of the selected project."""
    if not log:
        return ""
    last = log[-1]
    managed = last.run.startswith(queue.MANAGED)
    mode = "Supervised" if managed else "Standard"
    activity = "Last heartbeat" if last.event == "heartbeat" else "Last activity"

    def stamp(at: datetime) -> str:
        return at.astimezone(zone).isoformat(timespec="seconds", sep=" ")

    if last.event == runlog.STOP:
        status = "Stopped. The run released its claim."
    else:
        deadline = last.at.astimezone(UTC) + (queue.LEASE if managed else queue.SILENCE)
        if queue.expired(last, now or datetime.now(UTC)):
            status = f"Claim expired at {stamp(deadline)}. Eligible work can resume."
        else:
            status = f"Claim active until {stamp(deadline)} unless renewed or released."
    return (
        f"<p><strong>Queue snapshot · {mode}</strong><br>"
        f"{activity} at {stamp(last.at)}. {status} "
        "Schedule and pause rules still apply. Regenerate to refresh.</p>"
    )


def _times(timezone: tzinfo) -> str:
    return html.quiet(f"Times are in {html.safe(timezone)}.")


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
        html.quiet("A task is finished when it has a pull request."),
        _chart(_finished_per_day(by_task, timezone)),
        _step_times(by_task, level),
        _mistakes(by_task, level),
        *([] if pulls is None else [_pulls(pulls, timezone, level)]),
        f'<h{level} id="{tasks_id}">Tasks</h{level}>',
        _tasks(entries, by_task, timezone, named_by),
        _timelines(by_task, timezone),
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
        return later != runlog.NEEDS_OWNER
    return None


def _results(by_task: dict[int, list[Entry]]) -> list[str]:
    return [report.result(entries) for entries in by_task.values()]


def _first_reviews(by_task: dict[int, list[Entry]]) -> tuple[int, int]:
    """How many tasks the first review approved, and of how many that is known."""
    verdicts = [approved_at_first_review(entries) for entries in by_task.values()]
    return verdicts.count(True), len(verdicts) - verdicts.count(None)


def _numbers(by_task: dict[int, list[Entry]]) -> str:
    results = _results(by_task)
    average = report.average_minutes(by_task)
    approved, known = _first_reviews(by_task)
    parts = [
        html.number("Pull request", results.count("pull-request")),
        html.number("Back to the owner", results.count(runlog.NEEDS_OWNER)),
        html.number("Unfinished", results.count(report.UNFINISHED)),
        html.number(
            "Average working time with a pull request",
            html.NONE_YET if average is None else f"{average} min",
        ),
        html.share("Approved at the first review", approved, known, "reviewed tasks"),
    ]
    return html.numbers(parts)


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
        table += f"\n{html.quiet(note)}"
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
    rows = [
        html.bar_row(day, counts[day], html.count_width(counts[day], busiest))
        for day in days
    ]
    older = counts.total() - sum(counts[day] for day in days)
    return html.bar_table(names, rows), older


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
    amounts = report.split(whole, list(times.values()))
    shares = report.split(100, list(times.values()))
    note = (
        f"Total working time {whole} min. This is time, not Claude usage. Tasks "
        "that were built at the same time each count in full."
    )
    rows = [
        html.bar_row(step.capitalize(), f"{share}%", share, between=f"{amount} min")
        for step, amount, share in zip(times, amounts, shares, strict=True)
    ]
    table = html.bar_table(("Step", "Working time", "Share"), rows)
    return "\n".join([heading, html.quiet(note), table])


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
    rows = [
        f'<tr><th scope="row">{html.safe(kind)}</th><td>{tasks[kind]}</td>'
        f"<td>{html.safe(lessons.KINDS[kind])}</td></tr>"
        for kind in sorted(tasks, key=lambda kind: (-tasks[kind], kind))
    ]
    table = html.table(names, rows, "mistakes")
    return "\n".join([heading, html.quiet(note), table])


def _kinds_of_mistakes(entries: list[Entry]) -> set[str]:
    """The kinds in one task's reasons. An unknown kind counts as "other"."""
    kinds = (why.partition(": ")[0] for entry in entries for why in entry.why)
    return {kind if kind in lessons.KINDS else "other" for kind in kinds}


def _pulls(pulls: list[Pull], timezone: tzinfo, level: int = 2) -> str:
    """The section about how many of the factory's pull requests get merged."""
    parts = [
        f"<h{level}>Pull requests</h{level}>",
        html.quiet(
            "These are the pull requests from claude/factory- branches "
            "in the list that was given."
        ),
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
    parts = [
        html.number("Merged", merged),
        html.number("Closed without merging", finished - merged),
        html.number("Still open", still_open),
        html.share("Share merged", merged, finished, "finished pull requests"),
    ]
    return html.numbers(parts)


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
        table += f"\n{html.quiet(note)}"
    return table


def _benchmark(scores: Scores) -> str:
    parts = ["<h2>Benchmark score</h2>"]
    if scores.finished:
        note = (
            "A task is solved when its hidden checks and the project's tests pass "
            "and no protected file changed. Dates are in UTC."
        )
        rows = [_score(run) for run in reversed(scores.finished)]
        parts.append(html.quiet(note))
        parts.append(html.bar_table(("Date", "Tasks solved"), rows))
        if any(run.old_tasks for run in scores.finished):
            note = "Runs with an older list of tasks can't be compared with the others."
            parts.append(html.quiet(note))
    elif not scores.unfinished and not scores.unclear:
        parts.append("<p>The benchmark hasn't been run yet.</p>")
    parts += _left_out(scores)
    return "\n".join(parts)


def _left_out(scores: Scores) -> list[str]:
    """The notes about runs that the benchmark score leaves out."""
    parts = []
    if scores.unfinished:
        start, end = "1 run isn't", "It is"
        if scores.unfinished > 1:
            start, end = f"{scores.unfinished} runs aren't", "They are"
        note = f"{start} finished, because some tasks have no result. {end} left out."
        parts.append(html.quiet(note))
    if scores.unclear:
        start, end = "1 run", "It is"
        if scores.unclear > 1:
            start, end = f"{scores.unclear} runs", "They are"
        note = (
            f"{start} may not be finished. This copy of the project lacks the history "
            f"to check it. {end} left out."
        )
        parts.append(html.quiet(note))
    return parts


def _score(run: Run) -> str:
    # A full bar always means that every task was solved.
    width = html.count_width(run.solved, run.total)
    solved = f"{run.solved} of {run.total}"
    # Next to the count, the note would push this row's bar out of line.
    label = f"{run.date}<br>(older tasks)" if run.old_tasks else run.date
    return html.bar_row(label, solved, width, "count wide")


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
        html.quiet(note),
        html.bar_table(names, [_version(version) for version in versions]),
    ]
    return "\n".join(parts)


def _version(version: Version) -> str:
    width = html.count_width(version.solved, version.total)
    solved = f"{version.solved} of {version.total}"
    label = f"{html.safe(version.commit)}<br>({version.model})"
    return html.bar_row(label, solved, width, "count wide", between=version.date)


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
    rows = [_task(task, by_task[task], timezone) for task in newest_first]
    parts = [
        f'<div class="scroll" tabindex="0" role="region" aria-labelledby="{named_by}">',
        html.table(names, rows),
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
    columns = "".join(f"<td>{html.safe(cell)}</td>" for cell in cells)
    return f'<tr><th scope="row">#{html.safe(task)}</th>{columns}</tr>'


def _timelines(by_task: dict[int, list[Entry]], timezone: tzinfo) -> str:
    """Use native disclosure controls and omit free text and raw run names."""
    parts = [
        "<details><summary>Explore task histories</summary>",
        html.quiet(
            "First-review decisions are inferred from later events. "
            "Publishing can also mean a comment or label. "
            "Run numbers below are local to each task."
        ),
    ]
    groups = (
        (runlog.NEEDS_OWNER, "Needs attention"),
        (report.UNFINISHED, "In progress"),
        ("pull-request", "Pull request recorded"),
    )
    ordered = sorted(by_task.items(), key=lambda pair: pair[1][-1].at, reverse=True)
    for status, title in groups:
        rows = [(k, v) for k, v in ordered if report.result(v) == status]
        if not rows:
            continue
        parts.append(f"<details><summary>{title} ({len(rows)})</summary>")
        for task, entries in rows:
            parts.append(_timeline(task, entries, timezone))
        parts.append("</details>")
    return "\n".join([*parts, "</details>"])


def _timeline(task: int, entries: list[Entry], timezone: tzinfo) -> str:
    verdict = {True: "likely approved", False: "likely returned", None: "unknown"}
    first = verdict[approved_at_first_review(entries)]
    parts = [
        f"<details><summary>Task #{html.safe(task)} · {len(entries)} events</summary>",
        f"<p>First review (inferred) · {first}</p>",
        "<ol>",
    ]
    runs = {}
    allowed = (runlog.START, *runlog.STEPS, runlog.CHANGES, *runlog.RESULTS)
    for entry in entries:
        index = runs.setdefault(entry.run, len(runs) + 1)
        at = entry.at.astimezone(timezone)
        label = entry.event if entry.event in allowed else "unknown step"
        if entry.event == runlog.CHANGES and entry.why:
            label += " · " + ", ".join(sorted(_kinds_of_mistakes([entry])))
        parts.append(
            f'<li><time datetime="{at.isoformat()}">{at:%Y-%m-%d %H:%M}</time>'
            f" · Run {index} · {html.safe(label)}</li>"
        )
    return "\n".join([*parts, "</ol></details>"])
