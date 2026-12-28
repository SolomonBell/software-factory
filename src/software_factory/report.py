"""Turns the run log into a table that people can read."""

from collections import defaultdict
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import datetime, timedelta
from itertools import pairwise
from statistics import median

from software_factory import runlog
from software_factory.runlog import Entry

HEADER = [
    "| Task | Result | Working time | Runs | Reviews |",
    "| --- | --- | --- | --- | --- |",
]
UNFINISHED = "unfinished"
# The steps whose time is shown by itself. All other working time is "other".
TIMED_STEPS = ("plan", "build", "check", "review")
# The log doesn't say when a run was stopped. A silence before a restart that is shorter
# than this can also be a step of another task, or the pause between the restarts of
# two tasks that were stopped together.
SHORT_PAUSE = timedelta(minutes=5)
# With fewer tasks than this, a line of a table says too little to compare.
ENOUGH_TASKS = 10
MODEL_HEADER = [
    "| First built by | Tasks | Approved at the first review "
    "| A stronger model took over |",
    "| --- | --- | --- | --- |",
]
WITH, WITHOUT = "with a specialist", "without a specialist"

Span = tuple[datetime, datetime]


@dataclass(frozen=True)
class _FirstTry:
    """How one task went for the model that built it first."""

    model: str | None  # None means that the log doesn't say.
    approved: bool | None  # None means not reviewed yet.
    took_over: bool  # A stronger model built it later.
    before_review: bool  # And did so before the first review.
    unsure: bool  # Or it isn't known if one did, as a later build has no model.


@dataclass(frozen=True)
class _FirstBuild:
    """How one task went, and which specialists its first build had."""

    specialists: tuple[str, ...]
    approved: bool | None  # None means not reviewed yet.
    time: timedelta | None  # None means no pull request yet.


def text(entries: list[Entry], log: list[Entry] | None = None) -> str:
    """The table with totals below it.

    log is the whole run log, if entries are only a part of it.
    """
    by_task = group_by_task(entries)
    if not by_task:
        return table(entries)
    totals = [
        *_step_line(by_task),
        *_wait_line(entries),
        *_owner_line(by_task),
        *_totals(by_task),
        *_pace_lines(entries),
    ]
    models = _model_lines(by_task)
    if models:
        totals += ["", *models]
    since = specialists_since(entries if log is None else log)
    compared = _specialist_lines(by_task, since)
    if compared:
        totals += ["", *compared]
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

    A step lasts until the next entry of the same task in the same run, unless there
    is a wait before that one. So the parts add up to the working time.
    """
    times = dict.fromkeys((*TIMED_STEPS, "other"), timedelta())
    for entries in by_task.values():
        for entry, after in _worked(entries):
            step = entry.event if entry.event in TIMED_STEPS else "other"
            times[step] += after.at - entry.at
    return times


def _worked(entries: list[Entry]) -> Iterator[tuple[Entry, Entry]]:
    """The neighbours of one task that have no wait between them."""
    return (pair for pair in _neighbours(entries) if not _waited(*pair))


def _neighbours(entries: list[Entry]) -> Iterator[tuple[Entry, Entry]]:
    """Each entry of one task with the next one of the same run."""
    for run in _by_run(entries).values():
        yield from pairwise(sorted(run, key=lambda e: e.at))


def _by_run(entries: list[Entry]) -> dict[str, list[Entry]]:
    runs = defaultdict(list)
    for entry in entries:
        runs[entry.run].append(entry)
    return runs


def _waited(before: Entry, entry: Entry) -> bool:
    """Whether the time between two neighbours of one task is a wait, not work."""
    return _restarted(before, entry) or _answered(before, entry)


def _answered(before: Entry, entry: Entry) -> bool:
    """Whether a run went on here with a task that had gone back to the owner."""
    return entry.event == runlog.START and before.event == runlog.NEEDS_OWNER


def _restarted(before: Entry, entry: Entry) -> bool:
    """Whether a run that was stopped went on with a task here.

    before is the previous entry of the same task in the same run. After a result, the
    run was done with the task, so a new start isn't a restart.
    """
    return entry.event == runlog.START and before.event not in runlog.RESULTS


def _waits(run: list[Entry]) -> tuple[int, timedelta]:
    """How often one run was stopped and went on by itself, and how long it waited.

    The wait is all the time before a restart in which no task was worked on. If the
    whole run was silent for long right before it, no task was, even if another task
    then went on without a restart.
    """
    gaps = _gaps(run, _restarted)
    taken = _worked_spans(run)
    stops, waited = 0, timedelta()
    went_on = None  # When the last counted stop ended.
    for start, end in sorted(gaps, key=lambda gap: gap[1]):
        idle = _free(start, end, taken)
        taken.append((start, end))  # So that no time counts twice.
        waited += _length(idle)
        new = [u - s for s, u in idle if went_on is None or s >= went_on]
        together = went_on is not None and start < went_on
        if new and (not together or max(new) >= SHORT_PAUSE):
            stops += 1
            went_on = end
    return stops, waited


def _idle(run: list[Entry]) -> timedelta:
    """How long one run only waited, for a restart or for the owner.

    Time in which a task was worked on is left out, and waits that overlap count once.
    """
    taken = _worked_spans(run)
    idle = timedelta()
    for start, end in _gaps(run, _waited):
        idle += _length(_free(start, end, taken))
        taken.append((start, end))  # So that no time counts twice.
    return idle


def _gaps(run: list[Entry], is_gap: Callable[[Entry, Entry], bool]) -> list[Span]:
    """The time between all neighbours of a task in one run for which is_gap is true."""
    pairs = [p for task in group_by_task(run).values() for p in _neighbours(task)]
    return [(e.at, after.at) for e, after in pairs if is_gap(e, after)]


def _worked_spans(run: list[Entry]) -> list[Span]:
    """When one run worked on its tasks, without the long silences before restarts.

    A silence before the owner's answer stays in, because another task's step can take
    long without an entry.
    """
    silent = _long_silences(run, [end for _, end in _gaps(run, _restarted)])
    worked = _gaps(run, lambda e, after: not _waited(e, after))
    return [part for span in worked for part in _free(*span, silent)]


def _length(spans: list[Span]) -> timedelta:
    return sum((end - start for start, end in spans), timedelta())


def _long_silences(run: list[Entry], restarts: list[datetime]) -> list[Span]:
    """The time right before each restart without an entry for any task, if long."""
    times = [entry.at for entry in run if entry.task]
    spans = [(max((t for t in times if t < at), default=at), at) for at in restarts]
    return [(last, at) for last, at in spans if at - last >= SHORT_PAUSE]


def _free(start: datetime, end: datetime, taken: list[Span]) -> list[Span]:
    """The parts from start to end that no taken span covers."""
    free = []
    for since, until in sorted(taken):
        if since >= end:
            break
        if since > start:
            free.append((start, since))
        start = max(start, until)
    if start < end:
        free.append((start, end))
    return free


def _wait_line(entries: list[Entry]) -> list[str]:
    """The line about runs that were stopped and went on, if any waited."""
    waits = [_waits(run) for run in _by_run(entries).values()]
    whole = minutes(sum((waited for _, waited in waits), timedelta()))
    if not whole:
        return []
    stops = sum(count for count, _ in waits)
    return [
        f"Runs that stopped and went on by themselves: {_times(stops)}, "
        f"waiting {whole} min in all. This wait isn't working time."
    ]


def _owner_line(by_task: dict[int, list[Entry]]) -> list[str]:
    """The line about tasks that waited for the owner within a run, if any did.

    It adds up each task's whole wait, also if another task was worked on meanwhile.
    """
    waits = [gap for entries in by_task.values() for gap in _gaps(entries, _answered)]
    whole = minutes(_length(waits))
    if not whole:
        return []
    return [
        f"Tasks waited for the owner within a run: {_times(len(waits))}, "
        f"{whole} min in all. This wait isn't working time."
    ]


def _times(count: int) -> str:
    return "1 time" if count == 1 else f"{count} times"


def _step_line(by_task: dict[int, list[Entry]]) -> list[str]:
    """The line that says which step takes the time, if any time was taken."""
    times = step_times(by_task)
    total = sum(times.values(), timedelta())
    if not total:
        return []
    whole = minutes(total)
    amounts = split(whole, list(times.values()))
    shares = split(100, list(times.values()))
    parts = ", ".join(
        f"{step} {amount} min ({share}%)"
        for step, amount, share in zip(times, amounts, shares, strict=True)
    )
    return [f"Total working time {whole} min: {parts}"]


def split(whole: int, parts: list[timedelta]) -> list[int]:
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
        f"back to the owner: {results.count(runlog.NEEDS_OWNER)}, "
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

    Each run's time counts once, however many tasks it built at the same time. The
    time in which a run only waited, for a restart or for the owner, doesn't count.
    """
    count = tasks = 0
    total = waited = timedelta()
    for run in _by_run(entries).values():
        by_task = group_by_task(run).values()
        finished = sum(result(e) == "pull-request" for e in by_task)
        if finished:
            count += 1
            tasks += finished
            times = [entry.at for entry in run]
            wait = _idle(run)
            total += max(times) - min(times) - wait
            waited += wait
    if not count:
        return ["No run has finished a task yet, so what fits in an hour isn't known."]
    without = ", without the waits" if waited else ""
    first = (
        f"Runs that finished a task: {count}, tasks finished: {tasks}, "
        f"average run from first to last entry{without}: {minutes(total / count)} min"
    )
    if not minutes(total):
        return [
            first,
            "What fits in an hour isn't known yet, "
            "because these runs took less than a minute.",
        ]
    pace = tasks / (total / timedelta(hours=1))
    return [first, f"Tasks that fit in an hour of a run at that pace: about {pace:.1f}"]


def _model_lines(by_task: dict[int, list[Entry]]) -> list[str]:
    """The first tries of each model, or nothing if no model was ever saved."""
    every = (entry for entries in by_task.values() for entry in entries)
    if not any(e.event == "build" and e.model is not None for e in every):
        return []
    by_model = defaultdict(list)
    for entries in by_task.values():
        first = _first_try(entries)
        if first:
            by_model[first.model].append(first)
    not_known = len(by_model.pop(None, []))
    names = [name for name in runlog.MODELS if name in by_model]
    names += sorted(set(by_model) - set(runlog.MODELS))
    lines = ["First tries of each model:", ""]
    if names:
        rows = [_model_row(name, by_model[name]) for name in names]
        lines += [*MODEL_HEADER, *rows, ""]
    return lines + _model_notes({n: len(by_model[n]) for n in names}, not_known)


def _first_try(entries: list[Entry]) -> _FirstTry | None:
    """One task's first try, or None if it has no build."""
    # Imported here, because dashboard imports this module at its top.
    from software_factory.dashboard import approved_at_first_review

    builds = [i for i, entry in enumerate(entries) if entry.event == "build"]
    if not builds:
        return None
    model = entries[builds[0]].model
    takeover = next((i for i in builds[1:] if _stronger(entries[i].model, model)), None)
    before = takeover is not None and (
        approved_at_first_review(entries[: takeover + 1]) is None
    )
    # A later build without a saved model may or may not be a takeover.
    unsure = takeover is None and any(entries[i].model is None for i in builds[1:])
    approved = approved_at_first_review(entries)
    return _FirstTry(model, approved, takeover is not None, before, unsure)


def _stronger(model: str | None, than: str | None) -> bool:
    """Whether both are known models and the first is the stronger one."""
    order = runlog.MODELS
    if model not in order or than not in order:
        return False
    return order.index(model) > order.index(than)


def _model_row(name: str, tries: list[_FirstTry]) -> str:
    approved = _approved([t.approved for t in tries])
    takeovers = str(sum(t.took_over for t in tries))
    before = sum(t.before_review for t in tries)
    if before:
        takeovers += f" ({before} before the first review)"
    unsure = sum(t.unsure for t in tries)
    if unsure:
        takeovers += f", not known for {_tasks(unsure)}"
    return f"| {name} | {len(tries)} | {approved} | {takeovers} |"


def _approved(verdicts: list[bool | None]) -> str:
    """How many of the reviewed tasks were approved. None means not reviewed yet."""
    known = [verdict for verdict in verdicts if verdict is not None]
    return f"{sum(known)} of {len(known)} reviewed" if known else "none reviewed yet"


def _model_notes(counts: dict[str, int], not_known: int) -> list[str]:
    """What to keep in mind when reading the table. counts is tasks per model."""
    lines = []
    if not_known:
        they = "It is" if not_known == 1 else "They are"
        lines.append(
            f"Model of the first build not known: {_tasks(not_known)}. "
            f"{they} not in this table."
        )
    for name, count in counts.items():
        lines += _too_few(name, count)
    if counts:
        lines.append(
            "A task counts for the model that built it first, "
            "also if a stronger model took over before the review."
        )
    lines.append(
        "The lighter model gets the smaller tasks, "
        "so a higher share doesn't show that it is better."
    )
    return lines


def _too_few(name: str, count: int) -> list[str]:
    """The line that says so if a table's line has too few tasks to compare."""
    if count >= ENOUGH_TASKS:
        return []
    are = "is" if count == 1 else "are"
    return [
        f"{name}: {_tasks(count)} {are} too few to compare. "
        f"It takes at least {ENOUGH_TASKS}."
    ]


def specialists_since(log: list[Entry]) -> datetime | None:
    """When the log first names a specialist, or None if it never does.

    It has to be the whole log. With only a part of it, such as one project, the same
    task could count in one report and be left out of another.
    """
    return min((entry.at for entry in log if entry.specialists), default=None)


def _specialist_lines(
    by_task: dict[int, list[Entry]], since: datetime | None
) -> list[str]:
    """Tasks with and without a specialist, or nothing if none was built with one.

    since is when the log first names a specialist. Whether an older task had one isn't
    known, so those are only counted.
    """
    built, older = [], 0
    for entries in by_task.values():
        first = next((entry for entry in entries if entry.event == "build"), None)
        if first is None or since is None:
            continue
        if first.at < since:
            older += 1
        else:
            built.append(_first_build(first, entries))
    groups = {
        WITH: [task for task in built if task.specialists],
        WITHOUT: [task for task in built if not task.specialists],
    }
    if not groups[WITH]:
        return []
    by_name = defaultdict(list)
    for task in groups[WITH]:
        for name in set(task.specialists):
            by_name[name].append(task)
    names = sorted(by_name, key=lambda name: (-len(by_name[name]), name))
    return [
        "Tasks with and without a specialist:",
        "",
        *_built_table("Built", groups),
        "",
        *_built_table("Specialist", {name: by_name[name] for name in names}),
        "",
        *_specialist_notes(groups, by_name, names, older),
    ]


def _first_build(first: Entry, entries: list[Entry]) -> _FirstBuild:
    # Imported here, because dashboard imports this module at its top.
    from software_factory.dashboard import approved_at_first_review

    finished = result(entries) == "pull-request"
    time = working_time(entries) if finished else None
    return _FirstBuild(first.specialists, approved_at_first_review(entries), time)


def _built_table(first_column: str, groups: dict[str, list[_FirstBuild]]) -> list[str]:
    """A table with one line for each group of tasks."""
    lines = [
        f"| {first_column} | Tasks | Approved at the first review "
        "| Usual working time |",
        "| --- | --- | --- | --- |",
    ]
    for name, tasks in groups.items():
        approved = _approved([task.approved for task in tasks])
        times = [task.time for task in tasks if task.time is not None]
        usual = f"{minutes(median(times))} min" if times else "none finished yet"
        lines.append(f"| {name} | {len(tasks)} | {approved} | {usual} |")
    return lines


def _specialist_notes(
    groups: dict[str, list[_FirstBuild]],
    by_name: dict[str, list[_FirstBuild]],
    names: list[str],
    older: int,
) -> list[str]:
    """What to keep in mind when reading the two tables."""
    lines = []
    if older:
        were = "was" if older == 1 else "were"
        lines.append(
            f"Left out: {_tasks(older)} that {were} first built before the log had "
            "an entry for specialists."
        )
    for group, tasks in groups.items():
        lines += _too_few(group, len(tasks))
    few = [name for name in names if len(by_name[name]) < ENOUGH_TASKS]
    if few:
        which = f"Specialists with too few tasks to compare: {', '.join(few)}."
        if few == names:
            which = "Each specialist by itself has too few tasks to compare."
        lines.append(f"{which} It takes at least {ENOUGH_TASKS}.")
    if any(len(set(task.specialists)) > 1 for task in groups[WITH]):
        lines.append(
            "A task with two specialists counts in both of their lines, "
            "so those can add up to more than the total."
        )
    return [
        *lines,
        "Usual working time: half of the finished tasks took that long or less.",
        "The planner picks a specialist for other kinds of tasks than the rest, "
        "so a difference doesn't show that the specialist caused it.",
        "In the factory's own projects, many of the first tasks with a specialist "
        "were made to try one out.",
    ]


def _tasks(count: int) -> str:
    return "1 task" if count == 1 else f"{count} tasks"


def _row(number: int, entries: list[Entry]) -> str:
    """One task. Rows are rounded one by one, so their sum can differ from the total."""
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
    """The time that runs worked on one task.

    The wait between two runs doesn't count. Within a run, neither do the wait before a
    restart and the wait for the owner's answer.
    """
    return sum((after.at - e.at for e, after in _worked(entries)), timedelta())


def recent_text(
    entries: list[Entry], days: int, now: datetime, log: list[Entry] | None = None
) -> str:
    """Like text, but only for tasks with an entry in the last days."""
    # Dividing works for any number of days; timedelta(days=days) can overflow.
    day = timedelta(days=1)
    recent = {e.task for e in entries if e.task and (now - e.at) / day <= days}
    if not recent:
        period = "day" if days == 1 else f"{days} days"
        return f"Nothing was worked on in the last {period}."
    # Entries without a task, such as stop, still belong to their run's time.
    shown = [e for e in entries if not e.task or e.task in recent]
    return text(shown, entries if log is None else log)
