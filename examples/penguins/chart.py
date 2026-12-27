"""Draws what sets the three kinds of penguins apart, as one SVG picture.

It reads the clean table that clean.py writes, and uses only what comes with Python.
"""

import argparse
import csv
import math
import sys
from itertools import combinations, count
from pathlib import Path
from statistics import median, pstdev

from clean import CLEAN_FILE, SPECIES, CannotClean, check_number, same_file

CHART_FILE = Path(__file__).parent / "bills.svg"
CLEANING = "python examples/penguins/clean.py"

ACROSS, UP = "bill_length_mm", "bill_depth_mm"
SIZES = {
    ACROSS: "bill length",
    UP: "bill depth",
    "flipper_length_mm": "flipper length",
    "body_mass_g": "body mass",
}
NAMES = tuple(dict.fromkeys(SPECIES.values()))
# One line for each line in the picture. check_finding() makes sure that it is true.
TITLE = (
    "Adelie penguins usually have short",
    "bills, Gentoos long and thin ones,",
    "and Chinstraps long and thick ones",
)
FINDING = " ".join(TITLE)

WIDTH, HEIGHT = 360, 486
RIGHT, TOP, BOTTOM = 340, 134, 400
COLORS = {"Adelie": "#b84a00", "Chinstrap": "#0067a5", "Gentoo": "#00734f"}
SHAPES = {"Adelie": "circle", "Chinstrap": "triangle", "Gentoo": "square"}
LEGEND = {"Adelie": 18, "Chinstrap": 124, "Gentoo": 250}
FONT = "-apple-system, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif"

Penguin = dict[str, str | float | None]


class CannotDraw(Exception):
    """The table has nothing to draw, or something that the chart would get wrong."""


def read(path: Path) -> list[Penguin]:
    """The species and the four sizes of each row. None stands for a gap."""
    if not path.exists():
        raise CannotDraw(f"there is no table at {path}. This makes it: {CLEANING}")
    with path.open(encoding="utf-8-sig", newline="") as file:
        table = csv.DictReader(file, strict=True)
        header = table.fieldnames or []
        missing = [name for name in ("species", *SIZES) if name not in header]
        if missing:
            raise CannotDraw(f"missing column: {', '.join(missing)}")
        return [read_row(number, row) for number, row in enumerate(table, 1)]


def read_row(number: int, row: dict[str, str | None]) -> Penguin:
    try:
        if None in row or None in row.values():
            raise CannotDraw("it has more or fewer values than the header")
        if row["species"] not in NAMES:
            raise CannotDraw(f"unknown species: {row['species']!r}")
        for size in SIZES:
            if row[size]:
                check_number(size, row[size])
    except (CannotClean, CannotDraw) as problem:
        raise CannotDraw(f"row {number} below the header: {problem}") from None
    sizes = {size: float(row[size]) if row[size] else None for size in SIZES}
    return {"species": row["species"], **sizes}


def with_sizes(penguins: list[Penguin], sizes: tuple[str, ...]) -> list[Penguin]:
    return [one for one in penguins if all(one[size] is not None for size in sizes)]


def compare_pairs(penguins: list[Penguin]) -> list[tuple[int, tuple[str, str]]]:
    """How many penguins each pair of sizes mixes up, with the best pair first."""
    complete = with_sizes(penguins, tuple(SIZES))
    pairs = combinations(SIZES, 2)
    return sorted((mixed_up(complete, pair), pair) for pair in pairs)


def mixed_up(penguins: list[Penguin], pair: tuple[str, str]) -> int:
    """How many penguins have one of another species as their nearest penguin."""
    if not penguins:
        return 0
    # Without this, a gram would count as much as a millimeter.
    spreads = [pstdev(one[size] for one in penguins) or 1 for size in pair]
    scaled = [
        [one[size] / spread for size, spread in zip(pair, spreads, strict=True)]
        for one in penguins
    ]
    points = [(one["species"], at) for one, at in zip(penguins, scaled, strict=True)]
    total = 0
    for number, (species, point) in enumerate(points):
        same = other = math.inf
        for neighbor, (its_species, its_point) in enumerate(points):
            if its_species != species:
                other = min(other, math.dist(point, its_point))
            elif neighbor != number:
                same = min(same, math.dist(point, its_point))
        # Computers round, so equal distances can differ by a tiny bit.
        total += other < math.inf and other <= same + 1e-9
    return total


def middles(penguins: list[Penguin]) -> tuple[float, float]:
    return median(one[ACROSS] for one in penguins), median(one[UP] for one in penguins)


def check_finding(drawn: list[Penguin]) -> dict[str, tuple[int, int]]:
    """How many penguins of each species fit the title, and how many there are.

    Short, long, thin and thick mean below or above the middle one of all penguins.
    """
    length, depth = middles(drawn)
    fits = {
        "Adelie": lambda one: one[ACROSS] < length,
        "Gentoo": lambda one: one[ACROSS] > length and one[UP] < depth,
        "Chinstrap": lambda one: one[ACROSS] > length and one[UP] > depth,
    }
    result = {}
    for name in NAMES:
        species = [one for one in drawn if one["species"] == name]
        fitting = sum(map(fits[name], species))
        if fitting * 2 <= len(species) or not species:
            raise CannotDraw(
                f"the title isn't true for this table: it fits {fitting} of "
                f"{len(species)} {name} penguins"
            )
        result[name] = fitting, len(species)
    return result


def scale(values: list[float]) -> list[str]:
    """Round numbers around all values, as text: two to seven, equally far apart."""
    low, high = min(values), max(values)
    if low == high:
        low, high = low * 0.9, high * 1.1
    for power in count(math.floor(math.log10((high - low) / 6))):
        for digit in (1, 2, 5):
            step = float(f"{digit}e{power}")
            first, last = math.floor(low / step), math.ceil(high / step)
            if last - first <= 6:
                places = max(0, -power)
                return [f"{i * step:.{places}f}" for i in range(first, last + 1)]


def place(value: float, marks: list[str], start: float, end: float) -> float:
    low, high = float(marks[0]), float(marks[-1])
    return start + (value - low) / (high - low) * (end - start)


def text(x: float, y: float, words: str, more: str = "") -> str:
    return f'<text x="{x:.1f}" y="{y:.1f}"{more}>{words}</text>'


def shape(species: str, x: float, y: float, more: str = "") -> str:
    """The mark of a species with its center at this place."""
    if SHAPES[species] == "circle":
        return f'<circle{more} cx="{x:.1f}" cy="{y:.1f}" r="4"/>'
    if SHAPES[species] == "square":
        return f'<rect{more} x="{x - 3.5:.1f}" y="{y - 3.5:.1f}" width="7" height="7"/>'
    corners = ((0, -5.6), (4.8, 2.8), (-4.8, 2.8))
    points = " ".join(f"{x + right:.1f},{y + down:.1f}" for right, down in corners)
    return f'<polygon{more} points="{points}"/>'


def group(species: str, parts: list[str]) -> list[str]:
    color = COLORS[species]
    return [f'<g fill="{color}" fill-opacity="0.45" stroke="{color}">', *parts, "</g>"]


def axes(across: list[str], up: list[str], left: int) -> list[str]:
    lines, labels = [], []
    for mark in across:
        x = place(float(mark), across, left, RIGHT)
        lines.append(f'<line x1="{x:.1f}" y1="{TOP}" x2="{x:.1f}" y2="{BOTTOM}"/>')
        labels.append(text(x, BOTTOM + 18, mark, ' text-anchor="middle"'))
    for mark in up:
        y = place(float(mark), up, BOTTOM, TOP)
        lines.append(f'<line x1="{left}" y1="{y:.1f}" x2="{RIGHT}" y2="{y:.1f}"/>')
        labels.append(text(left - 6, y + 4.5, mark, ' text-anchor="end"'))
    middle = (left + RIGHT) / 2
    return [
        '<g stroke="#d1d9e0">', *lines, "</g>", *labels,
        text(10, TOP - 14, "Bill depth, top to bottom (mm)"),
        text(middle, BOTTOM + 37, "Bill length (mm)", ' text-anchor="middle"'),
    ]  # fmt: skip


def describe(drawn: list[Penguin]) -> str:
    """The chart in words, for people who can't see it."""
    parts = ["Each mark is one penguin."]
    for name in NAMES:
        species = [one for one in drawn if one["species"] == name]
        if species:
            length, depth = middles(species)
            parts.append(
                f"{name} ({SHAPES[name]}s): {len(species)} penguins, middle bill "
                f"length {length:g} mm, middle bill depth {depth:g} mm."
            )
    return " ".join(parts)


def draw(penguins: list[Penguin]) -> str:
    drawn = with_sizes(penguins, (ACROSS, UP))
    if not drawn:
        raise CannotDraw("no penguin has a bill length and a bill depth")
    across, up = (scale([one[size] for one in drawn]) for size in (ACROSS, UP))
    left = 16 + 8 * max(map(len, up))  # Enough room for the longest number.
    title = [
        text(10, 24 + 20 * i, line, ' font-size="16" font-weight="bold"')
        for i, line in enumerate(TITLE)
    ]
    legend, marks = [], []
    for name in COLORS:
        species = [one for one in drawn if one["species"] == name]
        legend += group(name, [shape(name, LEGEND[name], 88)])
        legend.append(text(LEGEND[name] + 10, 92.5, f"{name} ({len(species)})"))
        places = [
            (place(one[ACROSS], across, left, RIGHT), place(one[UP], up, BOTTOM, TOP))
            for one in species
        ]
        marks += group(name, [shape(name, x, y, f' class="{name}"') for x, y in places])
    left_out = len(penguins) - len(drawn)
    # Two lines, because letters are wider on some computers.
    notes = (
        f"{len(drawn)} penguins.",
        f"{left_out} without these measurements are left out.",
    )
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" '
        f'role="img" font-family="{FONT}" font-size="13" fill="#1f2328">',
        f"<title>{FINDING}</title>",
        f"<desc>{describe(drawn)} {notes[0]} {notes[1]}</desc>",
        f'<rect width="{WIDTH}" height="{HEIGHT}" fill="#ffffff"/>',
        *title, *legend, *axes(across, up, left), *marks,
        text(10, HEIGHT - 27, notes[0]), text(10, HEIGHT - 10, notes[1]),
        "</svg>",
    ]  # fmt: skip
    return "\n".join(lines) + "\n"


def report(penguins: list[Penguin]) -> str:
    """The numbers for the README. It stops if the title isn't true."""
    drawn = with_sizes(penguins, (ACROSS, UP))
    fitting = check_finding(drawn)
    lines = ["Penguins whose nearest penguin is of another species, for each pair:"]
    for number, pair in compare_pairs(penguins):
        lines.append(f"{number:>5}  {' and '.join(SIZES[size] for size in pair)}")
    lines.append("Penguins that fit the title, and the middle bill of the species:")
    for name, (fits, total) in fitting.items():
        length, depth = middles([one for one in drawn if one["species"] == name])
        lines.append(
            f"  {name}: {fits} of {total}, {length:g} mm long, {depth:g} mm deep"
        )
    return "\n".join(lines)


def run(source: Path, target: Path) -> str:
    if same_file(source, target):
        raise CannotDraw(f"{target} is the table to read, so it is never written to")
    penguins = read(source)
    picture = draw(penguins)
    numbers = report(penguins)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(picture, encoding="utf-8", newline="")
    return f"{numbers}\nWrote {target}"


def main(arguments: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Draw the bills of the penguins.")
    parser.add_argument(
        "--from", dest="source", type=Path, metavar="FILE", default=CLEAN_FILE,
        help="another clean table",
    )  # fmt: skip
    parser.add_argument(
        "--to", dest="target", type=Path, metavar="FILE", default=CHART_FILE,
        help="where the picture goes",
    )  # fmt: skip
    options = parser.parse_args(arguments)
    try:
        print(run(options.source, options.target))
    except (CannotClean, CannotDraw, OSError, UnicodeDecodeError, csv.Error) as problem:
        sys.exit(f"Stopped: {problem}")


if __name__ == "__main__":
    main()
