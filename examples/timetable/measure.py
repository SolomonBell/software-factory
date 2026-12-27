"""Measures how many steps timetable.py needs for conferences of different sizes.

The conferences are random, but their seeds are fixed, so they are the same every time.
Each talk has many small groups. That makes them hard: the bound is then often too low,
so the program has to search.
"""

import argparse
import random
import time
from statistics import median

from timetable import STEPS, Answer, Talk, solve

SIZES = (10, 20, 30, 40, 50, 60)
CONFERENCES = 20


def conference(talks: int, number: int) -> tuple[dict[str, int], list[Talk]]:
    chance = random.Random(f"{talks}/{number}")
    rooms = {f"Room {room}": 100 for room in range(1, 11)}
    groups = [f"group {group}" for group in range(4 * talks)]
    return rooms, [
        Talk(
            f"Talk {talk}",
            f"Speaker {talk}",
            tuple(chance.sample(groups, chance.randint(5, 8))),
            100,
        )
        for talk in range(talks)
    ]


def timed(talks: int, number: int) -> tuple[Answer, float]:
    rooms, all_talks = conference(talks, number)
    start = time.perf_counter()
    answer = solve(rooms, all_talks)
    return answer, time.perf_counter() - start


def table(sizes: tuple[int, ...], conferences: int, seconds: bool = False) -> str:
    lines = [["Talks", "Middle steps", "Most steps", "Proven"]]
    if seconds:
        lines[0].append("Slowest, in seconds")
    for talks in sizes:
        results = [timed(talks, number) for number in range(conferences)]
        steps = [answer.steps for answer, _ in results]
        proven = sum(answer.proven for answer, _ in results)
        middle = f"{median(steps):,.0f}"
        line = [str(talks), middle, f"{max(steps):,}", f"{proven} of {conferences}"]
        if seconds:
            line.append(f"{max(time for _, time in results):.2f}")
        lines.append(line)
    widths = [len(name) for name in lines[0]]
    return "\n".join("  ".join(map(str.rjust, line, widths)) for line in lines)


def main(arguments: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description=f"Count the steps of timetable.py, which stops at {STEPS:,}."
    )
    parser.add_argument(
        "--seconds", action="store_true", help="also show the slowest time"
    )
    options = parser.parse_args(arguments)
    print(table(SIZES, CONFERENCES, options.seconds))


if __name__ == "__main__":
    main()
