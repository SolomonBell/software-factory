"""Writes one page that compares the best models of an experiment.

It never picks the winner. It also says what the numbers can't show, such as a lead that
is only luck, and what was never tried.
"""

import json
import math
import re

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
# How often a mistake happened, such as "3 read as 8 (2 times)".
COUNTED = re.compile(r"(.*\S)\s*\(([0-9]{1,9}) times?\)", re.DOTALL)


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
    finalists = {id for id, _ in chosen}
    simple = experiment.simple_guess(tries)
    # What had the final test stays on the page, also if the mark is taken away later.
    always = finalists | ({simple.id} if simple else set())
    shown = [
        id for place, id in enumerate(order, start=1) if place <= SHOWN or id in always
    ]
    better = "Higher" if plan.higher_is_better else "Lower"
    parts = [
        f"# Which model is best?\n\n{_text(plan.goal)}",
        f"The score is {_text(plan.score)}. {better} is better. "
        "**You pick the winner.** This page only compares.",
        _table(groups, order, shown, tested, simple),
        _averages(plan, groups, shown),
        _simple(plan, groups, order, tested, finalists, simple),
        _luck(plan, groups, order),
        _probably_same(groups, order, tested, final_started=bool(chosen)),
        _kept_aside(tested, len(finalists)),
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
    groups: dict[str, list[Result]],
    order: list[str],
    shown: list[str],
    tested: dict[str, list[Result]],
    simple: Try | None,
) -> str:
    names = _detail_names(groups, shown)
    head = ["", "Model", "Settings", "Score", "On kept-aside data", "Training", "Size"]
    rows = [head + [_text(name) for name in names], ["---"] * (len(head) + len(names))]
    for id in shown:
        group = groups[id]
        note = ", the simple guess" if simple and id == simple.id else ""
        rows.append(
            [
                str(order.index(id) + 1),
                f"{_text(group[0].name)} (`{id}`){note}",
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
    if not more:
        return table
    # Next to a row from further down, "worse" alone would be wrong.
    than = f" than the first {SHOWN}" if len(shown) > SHOWN else ""
    return f"{table}\n\n{more} more did worse{than} and aren't shown."


def _simple(
    plan: Plan,
    groups: dict[str, list[Result]],
    order: list[str],
    tested: dict[str, list[Result]],
    finalists: set[str],
    simple: Try | None,
) -> str:
    """How the first model compares with the simple guess, if one is marked."""
    if not simple:
        return ""
    late = (
        " The final test started without the simple guess, so it can't be tested any "
        "more."
        if finalists and simple.id not in finalists
        else ""
    )
    if simple.id not in groups:
        return (
            f"**The simple guess (`{simple.id}`) has no score,** because not all of "
            "its trainings are finished. So it isn't in the table and can't be "
            f"compared.{late}"
        )
    first = order[0]
    if first == simple.id:
        return (
            "**No other choice did better in training than the simple guess** "
            f"(`{first}`).{late}"
        )
    both = first in tested and simple.id in tested
    scores = tested if both else groups
    where = "on the kept-aside data" if both else "in the first scores"
    one, other = (experiment.mean(scores[id]) for id in (first, simple.id))
    if math.isclose(one, other):
        verdict = "is just as good"
    else:
        better = (one > other) == plan.higher_is_better
        verdict = f"is {'better' if better else 'worse'} by {abs(one - other):.4g}"
    return (
        f"**Compared with the simple guess:** {where}, the first "
        f"model (`{first}`) has {one:.4g} and the simple guess (`{simple.id}`) has "
        f"{other:.4g}, so the first model {verdict}.{late}"
    )


def _detail_names(groups: dict[str, list[Result]], shown: list[str]) -> list[str]:
    return sorted({name for id in shown for one in groups[id] for name in one.details})


def _averages(plan: Plan, groups: dict[str, list[Result]], shown: list[str]) -> str:
    """Without this, an average "largest error" looks like the largest one of all."""
    names = [f'"{_text(name)}"' for name in _detail_names(groups, shown)]
    if not names or plan.repeats == 1:
        return ""
    return (
        f"The numbers under {_and(names)} are averages over the repeats in training. A "
        "single repeat can be higher or lower."
    )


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
    close = _close(groups, order)
    if not close:
        return (
            f"The first model was better than all others in each of its {plan.repeats} "
            "trainings."
        )
    names = ", ".join(f"`{id}`" for id in close[:SHOWN])
    more = f" and {len(close) - SHOWN} more" if len(close) > SHOWN else ""
    return (
        f"**Too close to call:** the scores of {names}{more} overlap with those of the "
        "first model. The order between them can be luck.\n\n"
        + _repeat_by_repeat(plan, groups, order[0], close[:SHOWN])
    )


def _close(groups: dict[str, list[Result]], order: list[str]) -> list[str]:
    """The choices with scores that overlap with those of the first one."""
    low, high = _ends(groups[order[0]])
    return [
        id
        for id in order[1:]
        if _ends(groups[id])[0] <= high and _ends(groups[id])[1] >= low
    ]


def _repeat_by_repeat(
    plan: Plan, groups: dict[str, list[Result]], first: str, others: list[str]
) -> str:
    """How often the first model won against each other one. It changes no order."""
    lines = []
    for id in others:
        wins, equal = _wins(plan, groups[first], groups[id])
        line = f"- `{first}` was better than `{id}` in {wins} of {plan.repeats} repeats"
        if equal:
            line += f", and {equal} {'was' if equal == 1 else 'were'} equal"
        lines.append(line)
    return (
        "**Repeat by repeat:** each line compares the training scores of two models "
        "that had the same seed.\n\n" + "\n".join(lines) + "\n\n"
        "This only means something if the project uses the seed in the same way for "
        "every choice, such as to pick the part of the data that gives the score. This "
        f"page can't check that. `{first}` is in first place because of these same "
        "scores, so it is likely to win more often. Even a win in every repeat can be "
        "luck."
    )


def _wins(plan: Plan, first: list[Result], other: list[Result]) -> tuple[int, int]:
    """In how many repeats the first one was better, and in how many it was equal."""
    scores = {one.seed: one.score for one in other}
    pairs = [(one.score, scores[one.seed]) for one in first]
    equal = sum(mine == theirs for mine, theirs in pairs)
    higher = sum(mine > theirs for mine, theirs in pairs)
    return higher if plan.higher_is_better else len(pairs) - equal - higher, equal


def _probably_same(
    groups: dict[str, list[Result]],
    order: list[str],
    tested: dict[str, list[Result]],
    final_started: bool,
) -> str:
    """Names choices that can't be told apart. It changes no order and no finalist."""
    alike: dict[tuple, list[str]] = {}
    for id in order:
        alike.setdefault(_outcome(groups[id]), []).append(id)
    same = [ids for ids in alike.values() if len(ids) > 1]
    parts = []
    for ids in same[:SHOWN]:
        part = _same_results(groups, ids, tested)
        if not final_started:
            part += _places_used_up(groups, order, ids)
        parts.append(part)
    if len(same) > SHOWN:
        parts.append(f"And {len(same) - SHOWN} more groups with the same results.")
    return "\n\n".join(parts)


def _outcome(group: list[Result]) -> tuple:
    """What two runs of the same model have in common. Time and speed always differ."""
    by_seed = sorted(group, key=lambda one: one.seed)
    return tuple((one.score, one.mistakes) for one in by_seed)


def _same_results(
    groups: dict[str, list[Result]], ids: list[str], tested: dict[str, list[Result]]
) -> str:
    first = groups[ids[0]]
    saved = any(one.mistakes for one in first)
    what = "score and mistakes" if saved else "score"
    when = "in every repeat" if len(first) > 1 else "in their only training"
    names = _differing(groups, ids)
    text = (
        f"{_and([f'`{id}`' for id in ids])} got exactly the same {what} {when}. "
        f"They differ only in {_and(names)}"
    )
    weaker = (
        ""
        if saved
        else " Only the scores were compared, because no mistakes were saved, so this "
        "is a weaker sign."
    )
    final = [id for id in ids if id in tested]
    if len({_outcome(tested[id]) for id in final}) > 1:
        which = "the same model" if len(final) == 2 else "all the same model"
        return (
            f"**Same results in training:** {text}.{weaker} But the final tests of "
            f"{_and([f'`{id}`' for id in final])} differ, so they are not {which}."
        )
    seem = "it seems" if len(names) == 1 else "these seem"
    return (
        f"**Probably the same model:** {text}, so {seem} to make no difference here."
        f"{weaker}"
    )


def _places_used_up(
    groups: dict[str, list[Result]], order: list[str], ids: list[str]
) -> str:
    finalists = order[:FINALISTS]
    used = sum(id in finalists for id in ids)
    if used < 2:
        return ""
    # As many better tries as it takes to push the second one out of the final test.
    needed = FINALISTS - order.index(ids[1])
    tries = "1 such try is" if needed == 1 else f"{needed} such tries are"
    return (
        f" **In the final test, they would use up {used} of the {len(finalists)} "
        "places.** To avoid that, add tries with clearly other settings to "
        f"`tries.toml`, not just another value of {_and(_differing(groups, ids))}, and "
        "train them before `factory experiment final`. Only a try that scores better "
        f"than these pushes them down, and {tries} needed. Nothing is left out by "
        "itself."
    )


def _differing(groups: dict[str, list[Result]], ids: list[str]) -> list[str]:
    """The names of the settings that aren't the same in all of these choices."""
    found: dict[str, set[str]] = {}
    for id in ids:
        for name, value in groups[id][0].settings.items():
            found.setdefault(name, set()).add(json.dumps(value))
    everywhere = set.intersection(*(set(groups[id][0].settings) for id in ids))
    return [
        _text(name)
        for name, values in found.items()
        if len(values) > 1 or name not in everywhere
    ]


def _and(words: list[str]) -> str:
    if len(words) > SHOWN:
        words = [*words[:SHOWN], f"{len(words) - SHOWN} more"]
    *others, last = words
    return f"{', '.join(others)} and {last}" if others else last


def _kept_aside(tested: dict[str, list[Result]], chosen: int) -> str:
    same = (
        " All repeats of the final test used the same kept-aside data. So the range of "
        "these scores doesn't show how much luck there is in which data was kept aside."
        if any(len(tests) > 1 for tests in tested.values())
        else ""
    )
    if len(tested) < chosen:
        return (
            f"**The final test isn't finished:** {len(tested)} of {chosen} models have "
            "all their results. `factory experiment final` goes on with it." + same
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
        "partly learned its examples by heart." + same
    )


def _mistakes(
    groups: dict[str, list[Result]], best: list[str], tested: dict[str, list[Result]]
) -> str:
    lines = []
    for id in best:
        lines += [f"- `{id}`: {line}" for line in _counted(tested.get(id, groups[id]))]
    if not lines:
        return "## Where the best ones make mistakes\n\nThe project didn't save this."
    return (
        "## Where the best ones make mistakes\n\n"
        "Each mistake is shown once for each model, with the number of repeats that "
        'named it. A count at the end, such as "(3 times)", doesn\'t make it another '
        "mistake. A repeat names at most ten mistakes, so the other repeats may have "
        "made it too.\n\n" + "\n".join(lines)
    )


def _counted(group: list[Result]) -> list[str]:
    """Each mistake once, the one that most repeats have in common first."""
    seeds: dict[str, set[int]] = {}
    counts: dict[str, list[int | None]] = {}
    for one in group:
        for text in one.mistakes:
            match = COUNTED.fullmatch(text)
            mistake = match[1] if match else text
            seeds.setdefault(mistake, set()).add(one.seed)
            counts.setdefault(mistake, []).append(int(match[2]) if match else None)
    repeats = "repeat" if len(group) == 1 else "repeats"
    return [
        f"{_text(mistake)}, in {len(seeds[mistake])} of {len(group)} {repeats}"
        f"{_how_often(counts[mistake])}"
        for mistake in sorted(seeds, key=lambda one: -len(seeds[one]))
    ]


def _how_often(counts: list[int | None]) -> str:
    # "Each" would be wrong if one of them didn't say how often.
    if None in counts:
        return ""
    low, high = min(counts), max(counts)
    if low == high:
        return f" ({low} {'time' if low == 1 else 'times'} each)"
    return f" ({low} to {high} times each)"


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
    took = _in_words(experiment.used_hours(results) * 3600)
    if plan.hours < 1:
        limit = _amount(f"{plan.hours * 60:g}", "minute")
    else:
        limit = _amount(f"{plan.hours:g}", "hour")
    lines = [
        f"- {len(groups)} of {len(tries)} choices of settings on the list have a "
        f"score, with {plan.repeats} trainings each.",
        f"- All trainings together took {took} of at most {limit}.",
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


def _in_words(seconds: float) -> str:
    if seconds < 1:
        return "less than 1 second"
    for length, unit in ((1, "second"), (60, "minute")):
        # Rounded first, so that 59.99 seconds are 1 minute and not 60 seconds.
        if round(seconds / length, 1) < 60:
            return _amount(f"{seconds / length:.1f}".removesuffix(".0"), unit)
    return _amount(f"{seconds / 3600:.1f}".removesuffix(".0"), "hour")


def _amount(number: str, unit: str) -> str:
    return f"{number} {unit}" if number == "1" else f"{number} {unit}s"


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
