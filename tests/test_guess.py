"""Tests only the words and numbers. test_experiment.py tests the command."""

from dataclasses import replace
from pathlib import Path

import pytest

from software_factory import experiment, guess, training

ROOT = Path(__file__).parent.parent
FOLDER = ROOT / "examples" / "digits" / "experiment"

DIGITS = """\
Rough guess: the 90 trainings that are left take about 1.6 minutes.
  Based on 25 finished trainings on the same data: 1 second on average, \
the shortest 0.9 seconds, the longest 1.3 seconds.
  Other settings can take much longer.
  It fits: 29.6 minutes of the plan's 30 minutes are left."""


def digits(hours=0.5):
    """The plan of the example, its first 25 results and their data."""
    plan = replace(experiment.load_plan(FOLDER), hours=hours)
    results = experiment.load_results(FOLDER)[:25]
    return plan, results, results[0].data


def timed(*seconds, hours, left):
    """The guess after finished trainings that took these times."""
    plan, results, data = digits(hours)
    results = [
        replace(one, seconds=time) for one, time in zip(results, seconds, strict=False)
    ]
    return guess.text(plan, results, data, left)


def test_the_digits_example_is_guessed_and_explained_in_the_docs():
    plan, results, data = digits()
    tries = experiment.load_tries(FOLDER, plan)
    left = training.count_left(plan, tries, results, data)
    assert left == 90
    assert guess.text(plan, results, data, left) == DIGITS
    docs = (ROOT / "docs" / "experiments.md").read_text("utf-8")
    assert f"```text\n{DIGITS}\n```" in docs


def test_the_docs_say_how_long_the_example_really_took():
    rest = [
        one.seconds
        for one in experiment.load_results(FOLDER)[25:]
        if one.kind == experiment.TRAIN
    ]
    assert len(rest) == 90
    assert (f"{sum(rest) / 60:.1f}", f"{max(rest):.1f}") == ("2.0", "2.7")


def test_too_little_time_says_how_many_would_fit():
    plan, results, data = digits(hours=0.02)
    assert guess.text(plan, results, data, 90).splitlines()[-1] == (
        "  It doesn't fit: 45.8 seconds of the plan's 1.2 minutes are left, "
        "enough for about 43 of the 90 trainings."
    )


@pytest.mark.parametrize(
    ("seconds", "hours", "left", "shown"),
    [
        # 36 seconds in all, of which some are used.
        ((6, 6), 0.01, 4, "It fits: 24 seconds of the plan's 36 seconds are left."),
        ((6, 6), 0.01, 5, "are left, enough for about 4 of the 5 trainings."),
        ((9, 21), 0.01, 1, "It doesn't fit: 6 seconds of the plan's 36 seconds are"),
        ((9, 21), 0.01, 1, "are left, not enough for one training."),
        ((9, 26), 0.01, 2, "1 second of the plan's 36 seconds is left, not enough"),
        ((1800,), 1, 1, "30 minutes of the plan's 1 hour are left."),
    ],
)
def test_the_guess_says_if_it_fits(seconds, hours, left, shown):
    assert shown in timed(*seconds, hours=hours, left=left)


@pytest.mark.parametrize("time", [0.1, 0.7, 1.03, 3.3])
def test_exactly_enough_time_fits(time):
    for left in range(1, 200):
        text = timed(time, time, hours=time * (left + 2) / 3600, left=left)
        assert "It fits" in text, left


def test_one_training_is_not_many():
    text = timed(1, hours=1, left=1)
    assert "the 1 training that is left takes about 1 second." in text
    assert "Based on 1 finished training on" in text


@pytest.mark.parametrize("time", [36, 40])
def test_used_up_hours_still_show_the_guess(time):
    assert timed(time, hours=0.01, left=3) == (
        f"Rough guess: the 3 trainings that are left take about {time * 3 / 60:g} "
        "minutes.\n"
        f"  Based on 1 finished training on the same data: {time} seconds on average, "
        f"the shortest {time} seconds, the longest {time} seconds.\n"
        "  Other settings can take much longer.\n"
        "  It doesn't fit, because no time is left. The time of the plan is used up "
        "(36 seconds)."
    )


@pytest.mark.parametrize("kind", ["failed", "stopped", "older data"])
def test_used_up_hours_without_a_finished_training_suggest_no_run(kind):
    plan, results, data = digits(hours=0.01)
    text = guess.text(plan, [other(results[0], kind)], data, 90)
    assert text.startswith("Can't guess yet")
    assert text.endswith("\n  The time of the plan is used up (36 seconds).")
    assert "factory experiment run" not in text


def test_trainings_that_took_no_time_do_not_fit_in_used_up_hours():
    plan, results, data = digits(hours=0.01)
    results = [replace(results[0], seconds=0), other(results[1], "failed")]
    assert "It doesn't fit, because no time" in guess.text(plan, results, data, 1)


@pytest.mark.parametrize(
    ("time", "shown"),
    [
        (0, "less than 0.1 seconds"),
        (0.04, "less than 0.1 seconds"),
        (0.06, "0.1 seconds"),
        (59.94, "59.9 seconds"),
        (59.99, "1 minute"),
        (90, "1.5 minutes"),
        (3599.9, "1 hour"),
        (9000, "2.5 hours"),
    ],
)
def test_times_have_a_fitting_unit(time, shown):
    text = timed(time, hours=100, left=1)
    assert f"takes about {shown}.\n" in text
    assert f"{shown} on average, the shortest {shown}, the longest {shown}." in text
    assert "It fits" in text


def other(one, kind):
    """Something that must not be used for the guess."""
    changes = {
        "failed": {"status": "failed", "score": None},
        "stopped": {"status": "stopped", "score": None},
        "older data": {"data": "older"},
        "final test": {"kind": "test"},
    }
    return replace(one, seconds=1000, **changes[kind])


@pytest.mark.parametrize("kind", ["failed", "stopped", "older data"])
def test_what_is_not_used_for_the_guess_still_uses_hours(kind):
    plan, results, data = digits()
    before = guess.text(plan, results, data, 90).splitlines()
    results.append(other(results[0], kind))
    after = guess.text(plan, results, data, 90).splitlines()
    assert after[:-1] == before[:-1]
    assert after[-1] == "  It fits: 12.9 minutes of the plan's 30 minutes are left."
    less = replace(plan, hours=0.3)
    assert "It fits" in guess.text(less, results[:-1], data, 90)
    assert "It doesn't fit" in guess.text(less, results, data, 90)


def test_a_final_test_changes_nothing():
    plan, results, data = digits()
    results.append(other(results[0], "final test"))
    assert guess.text(plan, results, data, 90) == DIGITS


@pytest.mark.parametrize(
    ("kind", "left"),
    [
        ("failed", "13.3 minutes"),
        ("stopped", "13.3 minutes"),
        ("older data", "13.3 minutes"),
        ("final test", "30 minutes"),
    ],
)
def test_without_a_finished_training_there_is_no_guess(kind, left):
    plan, results, data = digits()
    text = guess.text(plan, [other(results[0], kind)], data, 90)
    assert text.startswith("Can't guess yet")
    assert "factory experiment run" in text
    assert f"{left} of the plan's 30 minutes are left." in text
    assert ("older data don't count" in text) == (kind == "older data")
