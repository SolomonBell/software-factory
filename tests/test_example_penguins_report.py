"""Checks the report in examples/penguins against its README. It trains nothing."""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
PENGUINS = ROOT / "examples" / "penguins"
KINDS = ("Adelie", "Chinstrap", "Gentoo")


def read(path):
    return path.read_text(encoding="utf-8")


@pytest.fixture
def report():
    return read(PENGUINS / "report.md")


@pytest.fixture
def readme():
    return read(PENGUINS / "README.md")


def flat(text):
    """The text without line breaks, so that a new wrap changes nothing."""
    return " ".join(text.split())


def section(text, title):
    [part] = [one for one in text.split("\n## ") if one.partition("\n")[0] == title]
    return part.partition("\n")[2]


def species_rows(text):
    """The rows of the first table about the three species."""
    starts = tuple(f"| {kind} " for kind in KINDS)
    return [line for line in text.splitlines() if line.startswith(starts)][:3]


def test_the_first_five_lines_answer_both_questions(report):
    start = "\n".join(report.splitlines()[:5])
    for answer in ("Adelies", "Gentoos", "Chinstraps", "bills", "sex", "78 of 85"):
        assert answer in start
    assert "about 73 to 82" in start


def test_it_is_at_most_600_words_long(report):
    assert len(report.split()) <= 600


def test_the_table_is_the_one_in_the_readme(report, readme):
    rows = species_rows(report)
    assert len(rows) == 3
    assert rows == species_rows(section(readme, "What sets the species apart"))
    assert sum(int(row.split("|")[2]) for row in rows) == 342


def test_the_other_numbers_are_in_the_readme_too(report, readme):
    bills = section(report, "How the bills differ")
    assert "19 of 342" in bills
    assert "mixed up 20" in bills
    assert "| Mixed up, of 342 |" in readme
    assert "| bill length and bill depth | 19 |" in readme
    assert "| bill length and flipper length | 20 |" in readme
    sex = section(report, "How well the sex can be guessed")
    numbers = ("78 of 85", "43 of 85", "0.854 to 0.967", "0.482")
    for number in (*numbers, "102 nests", "38 nests"):
        assert number in sex
        assert number in flat(readme)


def test_each_part_names_its_command(report):
    command = "python examples/penguins/"
    assert f"`{command}chart.py`" in section(report, "How the bills differ")
    sex = section(report, "How well the sex can be guessed")
    assert f"`{command}train.py --final`" in sex
    source = section(report, "Where the data is from, and what was left out")
    assert f"`{command}clean.py`" in source
    again = section(report, "Run it again")
    assert re.findall(rf"^{command}(.+)$", again, re.M) == [
        "clean.py",
        "chart.py",
        "train.py --final",
    ]


def test_it_says_how_sure_the_guesses_are(report):
    sex = flat(section(report, "How well the sex can be guessed"))
    low, high = re.search(r"(0\.\d+) to (0\.\d+) of the guesses", sex).groups()
    assert f"about {float(low) * 85:.0f} to {float(high) * 85:.0f} of 85" in sex
    assert "could be luck" in sex
    assert "no likely range" in flat(section(report, "How the bills differ"))


def test_the_mistakes_are_those_of_the_final_test(report, readme):
    final = readme.partition("### The final test\n")[2].partition("\n### ")[0]
    wrong = dict.fromkeys(KINDS, 0)
    for kind, count in re.findall(r"^\| (\w+) \| (?:fe)?male \| (\d+) of", final, re.M):
        wrong[kind] += int(count)
    assert sum(wrong.values()) == 85 - 78
    for kind, count in wrong.items():
        assert f"{count} {kind}s" in section(report, "How well the sex can be guessed")


def test_seen_following_and_guessed_are_kept_apart(report):
    part = section(report, "Seen, following, guessed")
    assert re.findall(r"^\*\*(.+):\*\*$", part, re.M) == [
        "Seen",
        "Follows from it",
        "Only a guess",
    ]


def test_it_says_what_the_data_cannot_tell(report):
    limits = flat(section(report, "What the data can't tell"))
    for limit in ("of today", "other places", "perhaps fewer birds"):
        assert limit in limits
    # The bill length does best for the species, so this is only true for the sex.
    assert "which size best shows the sex" in limits


def test_it_names_the_source_and_what_was_left_out(report, readme):
    part = section(report, "Where the data is from, and what was left out")
    links = re.findall(r"\((https://doi\.org/[^)]+)\)", part)
    assert len(links) == 2
    assert all(f"<{link}>" in readme for link in links)

    def number(pattern):
        return int(re.search(pattern, part)[1])

    rows = number(r"has (\d+) rows")
    assert rows - number(r"(\d+) rows without measurements") == 342
    known = number(r"leaves\s+(\d+)")
    assert rows - number(r"(\d+) rows with unknown sex") == known == 248 + 85
    assert "248 + 85" in part


def test_each_number_of_what_was_left_out_has_the_right_command(report):
    part = section(report, "Where the data is from, and what was left out")
    start, bills, sex, guessing = flat(part).split(" - **")
    assert "344 rows (`python examples/penguins/clean.py`)" in start
    assert "2 rows" in bills and "`chart.py`" in bills
    assert "2 without these measurements are left out." in read(PENGUINS / "bills.svg")
    for number in ("11 rows", "6 Adelies", "5 Gentoos", "333 = 248 + 85"):
        assert number in sex
    assert "`train.py --final`" in sex
    assert "all else but species and sizes" in guessing


def test_a_reader_finds_it(readme):
    assert "](penguins/report.md)" in read(ROOT / "examples" / "README.md")
    assert "](report.md)" in readme.partition("\n## ")[0]
    assert "[`report.md`](report.md)" in section(readme, "The files")
