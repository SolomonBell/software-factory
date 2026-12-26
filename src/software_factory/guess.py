"""Guesses roughly how long the rest of an experiment takes, from what is done already.

It only informs. Which trainings run, and in which order, is up to training.py.
"""

import math
from pathlib import Path

from software_factory import experiment, training
from software_factory.experiment import DONE, TRAIN, ExperimentError, Plan, Result, Try


def for_folder(
    folder: Path, plan: Plan, tries: list[Try], results: list[Result]
) -> str:
    if not any(one.kind == TRAIN for one in results):
        # The data can be missing or very big, and isn't needed yet.
        return text(plan, results, "", len(tries) * plan.repeats)
    try:
        data, kept = training.current_fingerprints(folder, plan)
    except (ExperimentError, OSError) as error:
        return (
            "Can't guess how long it takes. Only trainings on the same data count, and "
            f"that can't be checked: {error}. {_hours_left(plan, results)}"
        )
    left = training.count_left(plan, tries, results, data)
    refused = training.final_started(results, kept)
    return text(plan, results, data, left, refused)


def text(
    plan: Plan, results: list[Result], data: str, left: int, refused: bool = False
) -> str:
    """The guess in plain words, for the trainings that are left on this data.

    Refused means that the final test has started.
    """
    if not left:
        return (
            "Nothing to guess: every training on the list has a result. Failed ones "
            "are done again only with --again."
        )
    if refused:
        return (
            f"Nothing to guess: the final test has started, so {_trainings(left)} on "
            "the list can't be done any more with this data."
        )
    finished = [one for one in results if one.kind == TRAIN and one.status == DONE]
    times = [one.seconds for one in finished if one.data == data]
    if not times:
        older = " Those on older data don't count." if finished else ""
        # Without time left, run would do nothing.
        advice = (
            "  Try a few first: use factory experiment run, stop it with Ctrl-C after "
            "a few trainings, and use this command again.\n"
            if _seconds_left(plan, results) > 0
            else ""
        )
        return (
            "Can't guess yet how long it takes, because no training on this data is "
            f"finished.{older}\n{advice}  {_hours_left(plan, results)}"
        )
    average = math.fsum(times) / len(times)
    if left == 1:
        what = "the 1 training that is left takes"
    else:
        what = f"the {left} trainings that are left take"
    return (
        f"Rough guess: {what} about {_in_words(average * left)}.\n"
        f"  Based on {len(times)} finished {_noun(len(times))} on the same data: "
        f"{_in_words(average)} on average, the shortest {_in_words(min(times))}, "
        f"the longest {_in_words(max(times))}.\n"
        "  Other settings can take much longer.\n"
        f"  {_fit(plan, results, average, left)}"
    )


def _fit(plan: Plan, results: list[Result], average: float, left: int) -> str:
    seconds = _seconds_left(plan, results)
    hours = _hours_left(plan, results)
    if seconds <= 0:
        return f"It doesn't fit, because no time is left. {hours}"
    # Rounded, because tiny errors of the computer must not turn 3 into 2.99999.
    room = round(seconds / average, 6) if average > 0 else left
    if room >= left:
        return f"It fits: {hours}"
    if room < 1:
        enough = "not enough for one training"
    else:
        enough = f"enough for about {int(room)} of the {left} trainings"
    return f"It doesn't fit: {hours.removesuffix('.')}, {enough}."


def _seconds_left(plan: Plan, results: list[Result]) -> float:
    """Worked out as in run."""
    return plan.hours * 3600 - experiment.used_hours(results) * 3600


def _hours_left(plan: Plan, results: list[Result]) -> str:
    whole = _in_words(plan.hours * 3600)
    seconds = _seconds_left(plan, results)
    if seconds <= 0:
        return f"The time of the plan is used up ({whole})."
    left = _in_words(seconds)
    verb = "is" if left.startswith(("1 ", "less")) else "are"
    return f"{left} of the plan's {whole} {verb} left."


def _trainings(number: int) -> str:
    return f"{number} {_noun(number)}"


def _noun(number: int) -> str:
    return "training" if number == 1 else "trainings"


def _in_words(seconds: float) -> str:
    if round(seconds, 1) <= 0:
        return "less than 0.1 seconds"
    for length, unit in ((1, "second"), (60, "minute")):
        # Rounded first, so that 59.99 seconds are 1 minute and not 60 seconds.
        if round(seconds / length, 1) < 60:
            return _amount(seconds / length, unit)
    return _amount(seconds / 3600, "hour")


def _amount(value: float, unit: str) -> str:
    number = f"{value:.1f}".removesuffix(".0")
    return f"{number} {unit}" if number == "1" else f"{number} {unit}s"
