"""Cleans the raw table of penguins from the palmerpenguins package.

It repairs only what it has a rule for. Anything it doesn't know stops it, because
the only other way would be a guess.
"""

import argparse
import csv
import importlib.util
import io
import math
import re
import sys
from collections.abc import Callable
from datetime import date
from pathlib import Path

CLEAN_FILE = Path(__file__).parent / "data" / "penguins.csv"
INSTALL = "pip install -r examples/penguins/requirements.txt"

COLUMNS = {
    "studyName": "study",
    "Sample Number": "sample",
    "Species": "species",
    "Region": "region",
    "Island": "island",
    "Stage": "stage",
    "Individual ID": "id",
    "Clutch Completion": "clutch_complete",
    "Date Egg": "egg_date",
    "Culmen Length (mm)": "bill_length_mm",
    "Culmen Depth (mm)": "bill_depth_mm",
    "Flipper Length (mm)": "flipper_length_mm",
    "Body Mass (g)": "body_mass_g",
    "Sex": "sex",
    "Delta 15 N (o/oo)": "delta_15_n",
    "Delta 13 C (o/oo)": "delta_13_c",
    "Comments": "comments",
}
RAW, CLEAN = list(COLUMNS), list(COLUMNS.values())

SPECIES = {
    "adelie penguin (pygoscelis adeliae)": "Adelie",
    "gentoo penguin (pygoscelis papua)": "Gentoo",
    "chinstrap penguin (pygoscelis antarctica)": "Chinstrap",
    "adelie": "Adelie",
    "gentoo": "Gentoo",
    "chinstrap": "Chinstrap",
}
SEXES = {"male": "male", "female": "female"}
# These stay as they are. Another word could be a typing mistake or a hidden gap.
KNOWN = {
    "region": {"Anvers"},
    "island": {"Biscoe", "Dream", "Torgersen"},
    "stage": {"Adult, 1 Egg Stage"},
    "clutch_complete": {"Yes", "No"},
}
SIZES = {"bill_length_mm", "bill_depth_mm", "flipper_length_mm", "body_mass_g"}
NUMBERS = SIZES | {"sample", "delta_15_n", "delta_13_c"}

RENAMED = "columns renamed"
TRIMMED = "values with spaces around them removed"
GAPS = "NA turned into an empty value"
SHORTENED = "species shortened"
LOWERED = "sex written in small letters"
DATED = "dates changed"
COPIES = "exact copy of an earlier row"
RULES = (RENAMED, TRIMMED, GAPS, SHORTENED, LOWERED, DATED)


class CannotClean(Exception):
    """The table has something that no rule knows."""


def clean(
    header: list[str], rows: list[list[str]]
) -> tuple[list[list[str]], dict[str, int]]:
    """The clean rows, without a header, and how much each rule changed."""
    counts = dict.fromkeys((*RULES, COPIES), 0)
    check_header(header)
    counts[RENAMED] = sum(a != b for a, b in zip(header, CLEAN, strict=True))
    kept: dict[tuple[str, str], list[str]] = {}
    for number, row in enumerate(rows, 1):
        try:
            new = clean_row(row, counts)
            study, id = new[CLEAN.index("study")], new[CLEAN.index("id")]
            earlier = kept.setdefault((study.lower(), id.lower()), new)
            if earlier is new:
                continue
            if earlier != new:
                raise CannotClean(f"study {study} already has another row for {id}")
            counts[COPIES] += 1
        except CannotClean as problem:
            raise CannotClean(f"row {number} below the header: {problem}") from None
    return list(kept.values()), counts


def check_header(header: list[str]) -> None:
    if header in (RAW, CLEAN):
        return
    # Compare with the names that the table seems to use.
    wanted = max(RAW, CLEAN, key=lambda names: len(set(names) & set(header)))
    problems = [f"missing column: {name}" for name in wanted if name not in header]
    problems += [f"unknown column: {name!r}" for name in header if name not in wanted]
    raise CannotClean(
        "; ".join(problems) or "the columns are repeated or in another order"
    )


def clean_row(row: list[str], counts: dict[str, int]) -> list[str]:
    if len(row) != len(CLEAN):
        raise CannotClean(f"{len(row)} values instead of {len(CLEAN)}")
    return [
        clean_value(name, value, counts) for name, value in zip(CLEAN, row, strict=True)
    ]


def clean_value(name: str, value: str, counts: dict[str, int]) -> str:
    def use(rule: str, change: Callable[[str], str]) -> None:
        nonlocal value
        new = change(value)
        counts[rule] += new != value
        value = new

    use(TRIMMED, str.strip)
    use(GAPS, lambda text: "" if text == "NA" else text)
    if not value:
        if name in ("study", "id"):
            raise CannotClean(f"{name} is empty, so nobody knows which penguin it is")
    elif name == "species":
        use(SHORTENED, lambda text: look_up(name, text, SPECIES))
    elif name == "sex":
        use(LOWERED, lambda text: look_up(name, text, SEXES))
    elif name == "egg_date":
        use(DATED, checked_date)
    elif name in NUMBERS:
        check_number(name, value)
    elif name in KNOWN and value not in KNOWN[name]:
        raise CannotClean(f"unknown {name}: {value!r}")
    return value


def look_up(name: str, text: str, words: dict[str, str]) -> str:
    if text.lower() not in words:
        raise CannotClean(f"unknown {name}: {text!r}")
    return words[text.lower()]


def checked_date(text: str) -> str:
    """The same date. Other formats are refused: 03/04 can be March or April."""
    try:
        if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", text):
            return date.fromisoformat(text).isoformat()
    except ValueError:
        pass  # Such as February 30.
    raise CannotClean(f"egg_date is not a real date like 2007-11-09: {text!r}")


def check_number(name: str, text: str) -> None:
    """Only looks, so that 39.10 doesn't become 39.1."""
    try:
        # Python would also read 1_000 and digits of other scripts.
        number = float(text) if text.isascii() and "_" not in text else math.nan
    except ValueError:
        number = math.nan
    if not math.isfinite(number):
        raise CannotClean(f"{name} is not a number: {text!r}")
    if name in SIZES and number <= 0:
        raise CannotClean(f"{name} can't be 0 or less: {text!r}")


def report(rows_in: int, rows_out: int, counts: dict[str, int]) -> str:
    if rows_in - counts[COPIES] != rows_out:
        raise CannotClean(
            f"the rows don't add up: {rows_in} in, {counts[COPIES]} removed, "
            f"{rows_out} out"
        )
    lines = [
        ("Rows in", rows_in),
        (f"  removed: {COPIES}", counts[COPIES]),
        ("Rows out", rows_out),
        ("Changed by each rule", ""),
        *((f"  {rule}", counts[rule]) for rule in RULES),
    ]
    return "\n".join(f"{text:<42}{number:>5}".rstrip() for text, number in lines)


def package_file() -> Path | None:
    """The raw table in the installed package, which doesn't have to be loaded."""
    spec = importlib.util.find_spec("palmerpenguins")
    if spec is None or spec.origin is None:
        return None
    return Path(spec.origin).parent / "data" / "penguins-raw.csv"


def read(path: Path) -> tuple[list[str], list[list[str]]]:
    with path.open(encoding="utf-8-sig", newline="") as file:
        table = list(csv.reader(file, strict=True))
    if not table:
        raise CannotClean("the file is empty")
    return table[0], table[1:]


def write(path: Path, rows: list[list[str]]) -> None:
    text = io.StringIO()
    csv.writer(text, lineterminator="\n").writerows([CLEAN, *rows])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.getvalue(), encoding="utf-8", newline="")


def same_file(one: Path, other: Path) -> bool:
    """Also true if one is a link to the other."""
    return one.exists() and other.exists() and one.samefile(other)


def run(source: Path | None, target: Path) -> str:
    packaged = package_file()
    source = source or packaged
    if source is None:
        raise CannotClean(f"palmerpenguins is not installed. This helps: {INSTALL}")
    for raw in (source, packaged):
        if raw and same_file(raw, target):
            raise CannotClean(f"{target} is a table to read, so it is never written to")
    header, rows = read(source)
    cleaned, counts = clean(header, rows)
    text = report(len(rows), len(cleaned), counts)
    write(target, cleaned)
    return f"{text}\nWrote {target}"


def main(arguments: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Clean the raw table of penguins.")
    parser.add_argument(
        "--from", dest="source", type=Path, metavar="FILE", help="another raw table"
    )
    parser.add_argument(
        "--to", dest="target", type=Path, metavar="FILE", default=CLEAN_FILE,
        help="where the clean table goes",
    )  # fmt: skip
    options = parser.parse_args(arguments)
    try:
        print(run(options.source, options.target))
    except (CannotClean, OSError, UnicodeDecodeError, csv.Error) as problem:
        sys.exit(f"Stopped: {problem}")


if __name__ == "__main__":
    main()
