"""Imitates the waiting line of a made-up cafe, with one and with two people serving.

The question: how much shorter is the wait with a second person, in the long run?

What is imitated: guests come at random times into one line. The first to come is the
first to be served, by whoever is free. The gaps between guests and the serving times
are both exponential: many are short and a few are long. A wait is the time until a
guest is served, without the serving itself.

What is left out: opening and closing, rush hours, breaks, groups, and guests who leave.

What goes in, both made up: the guests per hour and the average minutes to serve one.
Everything else is counted in minutes.

The exact averages are A. K. Erlang's formulas for the lines called M/M/1 and M/M/2.
They are in sections 4.3 and 5.2 of "Queueing Systems" by Ivo Adan and Jacques
Resing (2015).
"""

import argparse
import heapq
import math
import random
import sys
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from statistics import NormalDist, fmean, median, stdev

WARM_UP, COUNTED = 1000, 3000  # Guests in each repeat.
BUSIEST = Fraction(9, 10)  # Above this, the line settles too slowly for the warm-up.
ROUNDING_MINUTES = 1e-6
NAMES = {1: "one person", 2: "two people"}


class Refused(Exception):
    """The program can't work with these numbers."""


def make_guests(
    numbers: random.Random, count: int, gap_minutes: float, serving_minutes: float
) -> tuple[list[float], list[float]]:
    """The minute when each guest arrives, and how long it takes to serve each one."""

    # Python promises the same numbers in every version only for random().
    def exponential(average: float) -> float:
        return -math.log(1 - numbers.random()) * average

    arrivals, servings, now = [], [], 0.0
    for _ in range(count):
        now += exponential(gap_minutes)
        arrivals.append(now)
        servings.append(exponential(serving_minutes))
    return arrivals, servings


def waits(arrivals: list[float], servings: list[float], people: int) -> list[float]:
    """The minutes that each guest waits. They are served in the order they came."""
    free = [0.0] * people  # The minute when each person is free, the earliest first.
    result = []
    for arrival, serving in zip(arrivals, servings, strict=True):
        start = max(arrival, free[0])
        heapq.heapreplace(free, start + serving)
        result.append(start - arrival)
    return result


def check(found: dict[int, list[float]]) -> None:
    """What must always be true. If it isn't, the program has a mistake."""
    if any(min(some, default=0) < 0 for some in found.values()):
        raise RuntimeError("a guest waited less than no time")
    if len(found) == 2 and any(
        two > one + ROUNDING_MINUTES
        for one, two in zip(found[1], found[2], strict=True)
    ):
        raise RuntimeError("a guest waited longer with two people than with one")


def imitate(
    guests_per_hour: Fraction,
    minutes_to_serve: Fraction,
    repeats: int,
    seed: int,
    cases: list[int],
) -> tuple[dict[int, list[float]], dict[int, list[float]]]:
    """The average and the longest wait of each repeat, for each number of people."""
    numbers = random.Random(seed)
    gap_minutes, serving_minutes = float(60 / guests_per_hour), float(minutes_to_serve)
    averages, longest = {n: [] for n in cases}, {n: [] for n in cases}
    for _ in range(repeats):
        # Each repeat has new guests, but all cases in it have the same ones.
        arrivals, servings = make_guests(
            numbers, WARM_UP + COUNTED, gap_minutes, serving_minutes
        )
        found = {people: waits(arrivals, servings, people) for people in cases}
        check(found)
        for people, all_waits in found.items():
            counted = all_waits[WARM_UP:]
            averages[people].append(fmean(counted))
            longest[people].append(max(counted))
    return averages, longest


def mean_and_range(values: list[float]) -> tuple[float, float]:
    """The mean, and how far a 95% range goes to each side of it."""
    steps = NormalDist().inv_cdf(0.975)  # About 1.96.
    return fmean(values), steps * stdev(values) / math.sqrt(len(values))


def saved(averages: dict[int, list[float]]) -> tuple[float, float]:
    """The minutes that a second person saves. Each repeat gives one difference."""
    return mean_and_range(
        [one - two for one, two in zip(averages[1], averages[2], strict=True)]
    )


def busy(
    guests_per_hour: Fraction, minutes_to_serve: Fraction, people: int
) -> Fraction:
    """The part of the time in which each person serves. 1 or more is too much."""
    return guests_per_hour * minutes_to_serve / (60 * people)


def exact_average(
    guests_per_hour: Fraction, minutes_to_serve: Fraction, people: int
) -> float:
    """The average wait by the formula. Only for one or two people, less than 1 busy."""
    part = busy(guests_per_hour, minutes_to_serve, people) ** people
    return float(minutes_to_serve * part / (1 - part))


def why_no_average(
    guests: Decimal, guests_per_hour: Fraction, minutes_to_serve: Fraction, people: int
) -> str | None:
    """A sentence if this case has no average to show, or nothing."""
    part = busy(guests_per_hour, minutes_to_serve, people)
    if part <= BUSIEST:
        return None
    who = "1 person" if people == 1 else f"{people} people"
    if part < 1:
        return (
            f"With {who} more than 90% busy, the line settles, but too slowly for this"
            " program. So there is no average."
        )
    arrive = "guest an hour arrives" if guests == 1 else "guests an hour arrive"
    start = f"The line grows without end: {guests:f} {arrive}, and {who} can serve"
    if part == 1:
        return (
            f"{start} exactly as many. That isn't enough, because guests come at"
            " random times."
        )
    can = 60 * people / minutes_to_serve
    # Rounded down, so that it never looks like enough.
    short = Fraction(math.floor(can * 100), 100)
    return f"{start} {'' if short == can else 'about '}{float(short):g}."


def digits(value: float, wanted: int) -> int:
    """How many places after the point show this many digits of the value."""
    return max(0, wanted - 1 - math.floor(math.log10(value))) if value else 0


def with_range(middle: float, half: float) -> str:
    places = digits(half, 2)
    return f"{middle:.{places}f} +- {half:.{places}f}"


def table(
    averages: dict[int, list[float]],
    longest: dict[int, list[float]],
    exact: dict[int, float],
) -> list[str]:
    rows = [["Minutes of waiting", "average", "exact average", "the exact one is"]]
    rows[0] += ["longest, middle repeat", "longest, all repeats"]
    for people, values in averages.items():
        middle, half = mean_and_range(values)
        inside = "inside" if abs(middle - exact[people]) <= half else "outside"
        most = [median(longest[people]), max(longest[people])]
        rows.append(
            [
                NAMES[people],
                with_range(middle, half) if half else "nobody waited",
                f"{exact[people]:.{digits(half or exact[people], 2) + 1}f}",
                f"{inside} the range" if half else "not comparable",
                *(f"{value:.{digits(value, 3)}f}" for value in most),
            ]
        )
    # Small numbers have many digits, so the columns grow with the longest cell.
    width = max(len(cell) for row in rows[1:] for cell in row) + 4
    return [
        f"{'  ' if number else ''}{name}".ljust(26)
        + "".join(f"{cell:>{width}}" for cell in cells)
        for number, (name, *cells) in enumerate(zip(*rows, strict=True))
    ]


def run(guests: Decimal, minutes: Decimal, repeats: int, seed: int) -> str:
    guests_per_hour, minutes_to_serve = Fraction(guests), Fraction(minutes)
    # This is decided before any random number is drawn.
    reasons = {
        people: why_no_average(guests, guests_per_hour, minutes_to_serve, people)
        for people in NAMES
    }
    cases = [people for people, reason in reasons.items() if reason is None]
    lines = [reason for reason in reasons.values() if reason]
    if not cases:
        return "\n".join(lines)
    if lines:
        lines.append("")
    averages, longest = imitate(guests_per_hour, minutes_to_serve, repeats, seed, cases)
    exact = {n: exact_average(guests_per_hour, minutes_to_serve, n) for n in cases}
    lines += [
        f"A made-up cafe. Guests per hour: {guests:f}."
        f" Minutes to serve one: {minutes:f}.",
        f"{repeats} repeats with seed {seed}. Each leaves out {WARM_UP} guests and"
        f" counts the next {COUNTED}.",
        "",
        *table(averages, longest, exact),
        "",
        "+- is a 95% range. It says how sure the average is, not how long guests wait.",
        f"A longest wait is the longest among the {COUNTED} counted guests of one"
        " repeat.",
        "",
    ]
    if len(cases) == 2:
        middle, half = saved(averages)
        text = with_range(middle, half) if half else "no"
        lines.append(f"A second person saves {text} minutes of waiting on average.")
    else:
        lines.append(
            "There is no number for the time saved, because one person has no average."
        )
    return "\n".join(lines)


def read_number(name: str, text: str) -> Decimal:
    try:
        number = Decimal(text)
    except InvalidOperation:
        number = Decimal("nan")
    # Checked before it becomes a Fraction, which would hang on 1e999999999.
    if not number.is_finite() or not Decimal("0.01") <= number <= 1000:
        raise Refused(f"{name} needs a number from 0.01 to 1000, not {text!r}")
    return number


def main(arguments: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Imitate a cafe's waiting line.")
    parser.add_argument("--guests-per-hour", default="24", help="on average")
    parser.add_argument("--minutes-to-serve", default="2", help="on average")
    parser.add_argument("--repeats", type=int, default=200, help="from 30 to 1000")
    parser.add_argument(
        "--seed", type=int, default=188, help="another one gives other random guests"
    )
    options = parser.parse_args(arguments)
    try:
        guests = read_number("--guests-per-hour", options.guests_per_hour)
        minutes = read_number("--minutes-to-serve", options.minutes_to_serve)
        if not 30 <= options.repeats <= 1000:
            raise Refused(f"--repeats needs 30 to 1000, not {options.repeats}")
        if options.seed < 0:  # Python treats -1 like 1.
            raise Refused(f"--seed needs 0 or more, not {options.seed}")
        print(run(guests, minutes, options.repeats, options.seed))
    except Refused as problem:
        sys.exit(f"Stopped: {problem}")


if __name__ == "__main__":
    main()
