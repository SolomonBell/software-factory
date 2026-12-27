"""Decides what a model learns from, how the penguins are split, and how it is judged.

It uses only what comes with Python, so that made-up rows can test it without a package.
"""

import csv
import math
import random
import re
from collections import Counter
from hashlib import sha256
from pathlib import Path

from clean import CLEAN_FILE, SEXES, SPECIES, CannotClean, check_number

CLEANING = "python examples/penguins/clean.py"
KINDS = tuple(dict.fromkeys(SPECIES.values()))
SIZES = ("bill_length_mm", "bill_depth_mm", "flipper_length_mm", "body_mass_g")
NEEDED = ("species", "id", "sex", *SIZES)

LINEAR, FOREST = "linear model", "random forest"
CLEARLY = 40  # In so many of the 50 splits, the forest must be better to win.

Row = dict[str, str]


class CannotTrain(Exception):
    """The table has something that would make the training or its score wrong."""


def read(path: Path = CLEAN_FILE) -> list[Row]:
    if not path.exists():
        raise CannotTrain(f"there is no table at {path}. This makes it: {CLEANING}")
    with path.open(encoding="utf-8-sig", newline="") as file:
        table = csv.DictReader(file, strict=True)
        missing = [name for name in NEEDED if name not in (table.fieldnames or [])]
        if missing:
            raise CannotTrain(f"missing column: {', '.join(missing)}")
        rows = list(table)
    for number, row in enumerate(rows, 1):
        try:
            check(row)
        except (CannotClean, CannotTrain) as problem:
            raise CannotTrain(f"row {number} below the header: {problem}") from None
    return rows


def check(row: Row) -> None:
    if None in row or None in row.values():
        raise CannotTrain("it has more or fewer values than the header")
    if row["sex"] and row["sex"] not in SEXES:
        raise CannotTrain(f"unknown sex: {row['sex']!r}")
    for size in SIZES:
        if row[size]:
            check_number(size, row[size])
    nest(row)


def with_sex(rows: list[Row]) -> tuple[list[Row], Counter]:
    """The rows with a known sex, and how many of each species are left out."""
    left_out = Counter(row["species"] for row in rows if not row["sex"])
    return [row for row in rows if row["sex"]], left_out


def inputs(row: Row) -> list[float]:
    """All that a model gets: the species as three columns of 0 or 1, and the sizes."""
    species = [float(row["species"] == kind) for kind in KINDS]
    return species + [float(row[size]) if row[size] else math.nan for size in SIZES]


def count_gaps(rows: list[Row]) -> int:
    return sum(not row[size] for row in rows for size in SIZES)


def nest(row: Row) -> tuple[str, str]:
    """The rows of one species and nest number may be the same birds in other years."""
    match = re.fullmatch(r"(N[1-9][0-9]*)A[12]", row["id"])
    if not match:
        # A guess could put the same bird into training and test.
        raise CannotTrain(f"id doesn't look like N21A1: {row['id']!r}")
    return row["species"], match[1]


def parts(rows: list[Row], count: int, name: str) -> list[int]:
    """The part of each row, from 0. Rows of one nest are always in the same part.

    Another name gives another split. The order of the rows changes nothing.
    """

    def shuffled(one: tuple[str, str]) -> str:
        return sha256(f"{name} {one[0]} {one[1]}".encode()).hexdigest()

    nests = Counter(map(nest, rows))
    sizes: dict[str, list[int]] = {}
    part = {}
    for one in sorted(nests, key=shuffled):
        # Counted for each species, so that every part gets about as many of each.
        size = sizes.setdefault(one[0], [0] * count)
        part[one] = size.index(min(size))
        size[part[one]] += nests[one]
    return [part[nest(row)] for row in rows]


def split(rows: list[Row], count: int, name: str, part: int) -> tuple[list, list]:
    """The rows to learn from, and the rows of this part to check."""
    numbers = parts(rows, count, name)
    learn = [row for row, own in zip(rows, numbers, strict=True) if own != part]
    held_out = [row for row, own in zip(rows, numbers, strict=True) if own == part]
    return learn, held_out


def final_split(rows: list[Row]) -> tuple[list[Row], list[Row]]:
    """The training part, and the test part that is only for the final test."""
    return split(rows, 4, "final test", 0)


def compare(scores: list[float], others: list[float]) -> tuple[int, int]:
    """In how many splits the first model was better, and in how many equal."""
    pairs = list(zip(scores, others, strict=True))
    return sum(a > b for a, b in pairs), sum(a == b for a, b in pairs)


def choose(linear: list[float], forest: list[float]) -> str:
    """The rule for the winner. It was fixed before the final test."""
    better, _ = compare(forest, linear)
    return FOREST if better >= CLEARLY else LINEAR


def share(rows: list[Row], guesses: list[str]) -> float:
    return count_right(rows, guesses) / len(rows)


def count_right(rows: list[Row], guesses: list[str]) -> int:
    return sum(row["sex"] == guess for row, guess in zip(rows, guesses, strict=True))


def mistakes(
    rows: list[Row], guesses: list[str]
) -> dict[tuple[str, str], tuple[int, int]]:
    """Wrong guesses and all guesses, for each species and real sex."""
    wrong, total = Counter(), Counter()
    for row, guess in zip(rows, guesses, strict=True):
        kind = row["species"], row["sex"]
        total[kind] += 1
        wrong[kind] += guess != row["sex"]
    return {kind: (wrong[kind], total[kind]) for kind in sorted(total)}


def wrong_birds(rows: list[Row], guesses: list[str]) -> Counter:
    """How often each bird was guessed wrong. A bird can be in the list many times."""
    pairs = zip(rows, guesses, strict=True)
    return Counter(tuple(row.values()) for row, one in pairs if one != row["sex"])


def likely_range(
    rows: list[Row], guesses: list[str], draws: int = 10_000
) -> tuple[float, float]:
    """How far the share of right answers moves with other nests, in 95 of 100 draws.

    It draws whole nests, because the two birds of a nest belong together.
    """
    nests: dict[tuple[str, str], tuple[int, int]] = {}
    for row, guess in zip(rows, guesses, strict=True):
        right, total = nests.get(nest(row), (0, 0))
        nests[nest(row)] = right + (row["sex"] == guess), total + 1
    # Sorted, so that the order of the rows changes nothing.
    counts = [nests[one] for one in sorted(nests)]
    chance = random.Random(0)
    shares = []
    for _ in range(draws):
        drawn = chance.choices(counts, k=len(counts))
        shares.append(sum(right for right, _ in drawn) / sum(all for _, all in drawn))
    shares.sort()
    cut = draws // 40  # 2.5 percent on each side.
    return shares[cut], shares[-cut - 1]
