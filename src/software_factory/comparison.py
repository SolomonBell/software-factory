"""Writes one page that compares the best models of an experiment.

It never picks the winner. It also says what the numbers can't show, such as a lead that
is only luck, and what was never tried.
"""

from software_factory import experiment
from software_factory.experiment import (
    DONE,
    FAILED,
    FINALISTS,
    STOPPED,
    TEST,
    ExperimentError,
    Plan,
    Result,
    Try,
)

SHOWN = 10


def page(plan: Plan, tries: list[Try], results: list[Result], data: str) -> str:
    """The comparison as Markdown, for results on this data."""
    groups = experiment.complete(tries, results, data, plan.repeats)
    chosen = {
        (one.id, one.seed) for one in results if one.kind == TEST and one.data == data
    }
    _refuse_changed(plan, groups, chosen)
    if not groups:
        raise ExperimentError(
            f"no choice of settings has {plan.repeats} finished trainings on this data"
        )
    order = experiment.ranked(plan, groups)
    tested = {
        id: tests
        for id in order
        if len(tests := _tests(results, id, data)) == plan.repeats
    }
    better = "Higher" if plan.higher_is_better else "Lower"
    parts = [
        f"# Which model is best?\n\n{_text(plan.goal)}",
        f"The score is {_text(plan.score)}. {better} is better. "
        "**You pick the winner.** This page only compares.",
        _table(groups, order[:SHOWN], tested),
        _luck(plan, groups, order),
        _kept_aside(tested, len({id for id, _ in chosen})),
        _mistakes(groups, order[:FINALISTS], tested),
        _what_was_done(plan, tries, results, groups, data),
        _what_was_not(plan, results, data),
    ]
    return "\n\n".join(part for part in parts if part)


def _refuse_changed(
    plan: Plan, groups: dict[str, list[Result]], chosen: set[tuple[str, int]]
) -> None:
    """The page would hide a final test if the plan or the list changed after it."""
    if not chosen:
        return
    repeats = max(seed for _, seed in chosen) + 1
    if repeats != plan.repeats:
        raise ExperimentError(
            f"the final test was done with repeats = {repeats}. Set it back in the plan"
        )
    if gone := sorted({id for id, _ in chosen} - groups.keys()):
        raise ExperimentError(
            f"{', '.join(gone)} had the final test and is no longer on the list. "
            "Put it back"
        )


def _tests(results: list[Result], id: str, data: str) -> list[Result]:
    found = {
        one.seed: one
        for one in results
        if one.kind == TEST and one.id == id and one.data == data and one.status == DONE
    }
    return list(found.values())


def _table(
    groups: dict[str, list[Result]], shown: list[str], tested: dict[str, list[Result]]
) -> str:
    names = sorted({name for id in shown for one in groups[id] for name in one.details})
    head = ["", "Model", "Settings", "Score", "On kept-aside data", "Training", "Size"]
    rows = [head + [_text(name) for name in names], ["---"] * (len(head) + len(names))]
    for place, id in enumerate(shown, start=1):
        group = groups[id]
        rows.append(
            [
                str(place),
                f"{_text(group[0].name)} (`{id}`)",
                _text(experiment.describe(group[0].settings)),
                _scores(group),
                _scores(tested[id]) if id in tested else "not tested",
                _time(sum(one.seconds for one in group) / len(group)),
                _size(max(one.size for one in group)),
                *(_detail(group, name) for name in names),
            ]
        )
    table = "\n".join(f"| {' | '.join(row)} |" for row in rows)
    more = len(groups) - len(shown)
    return f"{table}\n\n{more} more did worse and aren't shown." if more else table


def _luck(plan: Plan, groups: dict[str, list[Result]], order: list[str]) -> str:
    if len(order) == 1:
        return (
            "Only one choice of settings has a score, so there is nothing to compare."
        )
    if plan.repeats == 1:
        return (
            "Each model was trained once. So nobody knows how much of a difference is "
            "luck, and a small lead means little."
        )
    low, high = _ends(groups[order[0]])
    close = [
        id
        for id in order[1:]
        if _ends(groups[id])[0] <= high and _ends(groups[id])[1] >= low
    ]
    if not close:
        return (
            f"The first model was better than all others in each of its {plan.repeats} "
            "trainings."
        )
    names = ", ".join(f"`{id}`" for id in close[:SHOWN])
    more = f" and {len(close) - SHOWN} more" if len(close) > SHOWN else ""
    return (
        f"**Too close to call:** the scores of {names}{more} overlap with those of the "
        "first model. The order between them can be luck."
    )


def _kept_aside(tested: dict[str, list[Result]], chosen: int) -> str:
    if len(tested) < chosen:
        return (
            f"**The final test isn't finished:** {len(tested)} of {chosen} models have "
            "all their results. `factory experiment final` goes on with it."
        )
    if not tested:
        return (
            "**Not final yet.** The scores come from data that was also used to "
            "choose, so they look better than they are. `factory experiment final` "
            "tests the best models on data that was kept aside."
        )
    return (
        "The score on kept-aside data is the one to trust. It comes from data that was "
        "used for nothing else. If it is much worse than the first score, the model "
        "partly learned its examples by heart."
    )


def _mistakes(
    groups: dict[str, list[Result]], best: list[str], tested: dict[str, list[Result]]
) -> str:
    lines = []
    for id in best:
        found = [text for one in tested.get(id, groups[id]) for text in one.mistakes]
        lines += [f"- `{id}`: {_text(text)}" for text in dict.fromkeys(found)]
    if not lines:
        return "## Where the best ones make mistakes\n\nThe project didn't save this."
    return "## Where the best ones make mistakes\n\n" + "\n".join(lines)


def _what_was_done(
    plan: Plan,
    tries: list[Try],
    results: list[Result],
    groups: dict[str, list[Result]],
    data: str,
) -> str:
    newest = experiment.trained(results, data)
    listed = {one.id for one in tries}
    failed = [one for one in newest.values() if one.status == FAILED]
    hours = experiment.used_hours(results)
    lines = [
        f"- {len(groups)} of {len(tries)} choices of settings on the list have a "
        f"score, with {plan.repeats} trainings each.",
        f"- All trainings together took {hours:.1f} of at most {plan.hours:g} hours.",
    ]
    if unfinished := len(tries) - len(groups):
        lines.append(
            f"- {unfinished} failed or were not finished, so they aren't ranked."
        )
    lines += [
        f"  - `{one.id}` ({_text(experiment.describe(one.settings))}), "
        f"seed {one.seed}: {_text(one.why)}"
        for one in failed[:SHOWN]
    ]
    if len(failed) > SHOWN:
        lines.append(f"  - {len(failed) - SHOWN} more failed.")
    if removed := len({id for id, _ in newest} - listed):
        lines.append(f"- {removed} were tried and later taken off the list.")
    if any(one.data != data for one in results):
        lines.append("- Results on older data are left out.")
    if len({one.code for group in groups.values() for one in group}) > 1:
        lines.append(
            "- The project's code changed between trainings, so a part of a difference "
            "can come from that."
        )
    return "## What was done\n\n" + "\n".join(lines)


def _what_was_not(plan: Plan, results: list[Result], data: str) -> str:
    done = experiment.trained(results, data).values()
    # A failed training was tried too. The page lists those above.
    tried = [one.settings for one in done if one.status != STOPPED]
    left = experiment.never_tried(plan, tried)
    lines = [f"- {_text(line)}" for line in left]
    lines.append("- Not every mix of the settings above, and nothing outside the plan.")
    return "## What was never tried\n\n" + "\n".join(lines)


def _ends(group: list[Result]) -> tuple[float, float]:
    scores = [one.score for one in group]
    return min(scores), max(scores)


def _scores(group: list[Result]) -> str:
    middle = f"{experiment.mean(group):.4g}"
    low, high = _ends(group)
    return middle if len(group) == 1 else f"{middle} ({low:.4g} to {high:.4g})"


def _detail(group: list[Result], name: str) -> str:
    values = [one.details[name] for one in group if name in one.details]
    return f"{sum(values) / len(values):.4g}" if values else ""


def _time(seconds: float) -> str:
    if seconds < 60:
        return f"{seconds:.1f} s"
    return f"{seconds / 60:.1f} min" if seconds < 3600 else f"{seconds / 3600:.1f} h"


def _size(size: float) -> str:
    for unit in ("bytes", "KB", "MB"):
        if size < 1000:
            return f"{size:.0f} {unit}"
        size /= 1000
    return f"{size:.1f} GB"


def _text(text: str) -> str:
    """Keeps words from a project from changing the page."""
    for mark in ("\\", "|", "<", "`", "*", "_", "[", "@", "#"):
        text = text.replace(mark, f"\\{mark}")
    return " ".join(text.split())
