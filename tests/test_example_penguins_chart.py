"""Checks the chart in examples/penguins with made-up rows, without any package."""

import csv
import importlib.util
import os
import re
import sys
import xml.etree.ElementTree as ElementTree
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
PENGUINS = ROOT / "examples" / "penguins"
HEADER = [
    "species", "bill_length_mm", "bill_depth_mm", "flipper_length_mm", "body_mass_g",
    "sex",
]  # fmt: skip


@pytest.fixture(autouse=True)
def program(monkeypatch):
    """The program, loaded where importing the packages of the example fails."""
    for name in ("palmerpenguins", "pandas", "numpy"):
        monkeypatch.setitem(sys.modules, name, None)
    # chart.py uses clean.py, which is next to it.
    monkeypatch.syspath_prepend(PENGUINS)
    monkeypatch.delitem(sys.modules, "clean", raising=False)
    spec = importlib.util.spec_from_file_location("chart", PENGUINS / "chart.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    yield module
    sys.modules.pop("clean", None)


def row(species, length, depth, flipper=200, mass=4000, sex="male"):
    return [species, length, depth, flipper, mass, sex]


# They fit the title: the middle length is 45 and the middle depth is 17.
FITTING = [
    row("Adelie", 36, 18),
    row("Adelie", 38, 17),
    row("Adelie", 40, 19),
    row("Gentoo", 46, 14),
    row("Gentoo", 48, 15),
    row("Gentoo", 45, 13),
    row("Chinstrap", 50, 20),
]


def save(path, rows, header=HEADER):
    with path.open("w", encoding="utf-8", newline="") as file:
        csv.writer(file).writerows([header, *rows])
    return path


def draw(program, tmp_path, rows):
    """The picture of these rows. The title doesn't have to be true for them."""
    return ElementTree.fromstring(
        program.draw(program.read(save(tmp_path / "table.csv", rows)))
    )


def run(program, source, target):
    program.main(["--from", str(source), "--to", str(target)])


def refused(program, tmp_path, rows, **options):
    """What the program says when it stops. It must not write anything."""
    target = tmp_path / "chart.svg"
    with pytest.raises(SystemExit) as stop:
        run(program, save(tmp_path / "table.csv", rows, **options), target)
    assert not target.exists()
    return stop.value.code


def tag(element):
    return element.tag.rpartition("}")[2]


def all_of(picture, name):
    return [one for one in picture.iter() if tag(one) == name]


def marks(picture):
    """The species and the element of each penguin, without the legend."""
    return [(one.get("class"), one) for one in picture.iter() if one.get("class")]


def center(mark):
    if tag(mark) == "circle":
        return float(mark.get("cx")), float(mark.get("cy"))
    if tag(mark) == "rect":
        x, y, width, height = (
            float(mark.get(name)) for name in ("x", "y", "width", "height")
        )
        return x + width / 2, y + height / 2
    corners = [tuple(map(float, one.split(","))) for one in mark.get("points").split()]
    return tuple(sum(values) / len(corners) for values in zip(*corners, strict=True))


def words(picture):
    return " ".join(one.text for one in all_of(picture, "text"))


def grid(picture):
    """Where the grid lines are, by the number that is written next to each one."""
    numbers = [one for one in all_of(picture, "text") if is_number(one.text)]
    across, up = {}, {}
    for line in all_of(picture, "line"):
        x1, y1, x2, y2 = (float(line.get(name)) for name in ("x1", "y1", "x2", "y2"))
        if x1 == x2:
            [label] = [
                one
                for one in numbers
                if one.get("text-anchor") == "middle" and float(one.get("x")) == x1
            ]
            across[float(label.text)] = x1
        else:
            assert y1 == y2
            [label] = [
                one
                for one in numbers
                if one.get("text-anchor") == "end" and 0 < float(one.get("y")) - y1 < 6
            ]
            up[float(label.text)] = y1
    assert len(across) + len(up) == len(numbers)
    return across, up


def is_number(text):
    return re.fullmatch(r"\d+(\.\d+)?", text) is not None


def committed():
    return ElementTree.parse(PENGUINS / "bills.svg").getroot()


def readme():
    return (PENGUINS / "README.md").read_text(encoding="utf-8")


def test_each_mark_lands_next_to_its_numbers(program, tmp_path):
    rows = [
        row("Adelie", 30, 12),
        row("Chinstrap", 60, 22),
        row("Gentoo", 45, 14),
        row("Adelie", 35, 20),
        row("Chinstrap", 50, 16),
    ]
    picture = draw(program, tmp_path, rows)
    across, up = grid(picture)
    assert list(across) == [30, 35, 40, 45, 50, 55, 60]
    assert list(up) == [12, 14, 16, 18, 20, 22]
    assert across[30] < across[60]
    assert up[22] < up[12]  # More depth is higher up, and y counts downwards.
    drawn = sorted((name, *center(mark)) for name, mark in marks(picture))
    expected = sorted((one[0], across[one[1]], up[one[2]]) for one in rows)
    for (name, x, y), (its_name, its_x, its_y) in zip(drawn, expected, strict=True):
        assert name == its_name
        assert (x, y) == pytest.approx((its_x, its_y), abs=0.1)


def test_a_mark_between_two_lines_is_in_the_right_proportion(program, tmp_path):
    rows = [row("Gentoo", 30, 12), row("Gentoo", 60, 22), row("Gentoo", 41, 14.5)]
    picture = draw(program, tmp_path, rows)
    across, up = grid(picture)
    x, y = center(marks(picture)[2][1])
    assert x == pytest.approx(across[40] + (across[45] - across[40]) / 5, abs=0.1)
    assert y == pytest.approx(up[14] + (up[16] - up[14]) / 4, abs=0.1)


@pytest.mark.parametrize(
    "rows",
    [
        [row("Adelie", 39.1, 18.7)],
        [row("Gentoo", 47, 15), row("Gentoo", 47, 15)],
        [row("Adelie", 39, 18), row("Gentoo", 47000, 15000)],
        [row("Adelie", 0.004, 0.0031), row("Gentoo", 0.0047, 0.0032)],
    ],
    ids=["one", "equal", "very large", "very small"],
)
def test_odd_sizes_stay_inside_the_picture(program, tmp_path, rows):
    picture = draw(program, tmp_path, rows)
    across, up = grid(picture)
    assert 2 <= len(across) <= 7
    assert 2 <= len(up) <= 7
    # A digit is at most 8 units wide at this size of text.
    widest = max(
        len(one.text) for one in all_of(picture, "text") if is_number(one.text)
    )
    assert min(across.values()) - 6 - 8 * widest >= 0
    assert max(across.values()) <= program.WIDTH
    for name, mark in marks(picture):
        x, y = center(mark)
        assert min(across.values()) - 0.1 <= x <= max(across.values()) + 0.1, name
        assert min(up.values()) - 0.1 <= y <= max(up.values()) + 0.1, name


def test_rows_with_gaps_are_left_out_and_counted(program, tmp_path):
    gaps = [row("Adelie", "", 18), row("Gentoo", 47, ""), row("Chinstrap", "", "")]
    target = tmp_path / "chart.svg"
    run(program, save(tmp_path / "table.csv", [*gaps, *FITTING]), target)
    picture = ElementTree.parse(target).getroot()
    assert Counter(name for name, _ in marks(picture)) == {
        "Adelie": 3, "Gentoo": 3, "Chinstrap": 1,
    }  # fmt: skip
    said = "7 penguins. 3 without these measurements are left out."
    assert said in words(picture)
    assert said in all_of(picture, "desc")[0].text
    for name in ("Adelie (3)", "Gentoo (3)", "Chinstrap (1)"):
        assert name in words(picture)


def test_a_gap_in_another_column_changes_nothing(program, tmp_path):
    picture = program.draw(program.read(save(tmp_path / "full.csv", FITTING)))
    gaps = [row(*one[:3], "", "", "") for one in FITTING]
    assert program.draw(program.read(save(tmp_path / "gaps.csv", gaps))) == picture
    run(program, tmp_path / "gaps.csv", tmp_path / "chart.svg")
    assert (tmp_path / "chart.svg").read_text(encoding="utf-8") == picture


def test_no_penguin_to_draw_stops_it(program, tmp_path):
    for rows in ([], [row("Adelie", "", 18)]):
        assert "no penguin has a bill length" in refused(program, tmp_path, rows)


@pytest.mark.parametrize(
    ("column", "value"),
    [
        ("species", "Emperor"),
        ("species", ""),
        ("bill_length_mm", "0"),
        ("bill_depth_mm", "-1"),
        ("bill_depth_mm", "nan"),
        ("bill_length_mm", "39,1"),
        ("flipper_length_mm", "long"),
        ("body_mass_g", "NA"),
    ],
)
def test_a_wrong_value_stops_it(program, tmp_path, column, value):
    wrong = row("Adelie", 38, 18)
    wrong[HEADER.index(column)] = value
    message = refused(program, tmp_path, [FITTING[0], wrong, *FITTING])
    assert "row 2 " in message
    assert column in message
    assert repr(value) in message


def test_a_broken_table_stops_it(program, tmp_path):
    short = refused(program, tmp_path, [FITTING[0], FITTING[1][:-1]])
    assert "row 2 " in short
    missing = refused(program, tmp_path, [], header=["species", "bill_length_mm"])
    assert "missing column: bill_depth_mm, flipper_length_mm, body_mass_g" in missing


def test_a_missing_table_names_the_program_that_makes_it(program, tmp_path):
    with pytest.raises(SystemExit) as stop:
        run(program, tmp_path / "none.csv", tmp_path / "chart.svg")
    assert "python examples/penguins/clean.py" in stop.value.code
    assert not (tmp_path / "chart.svg").exists()


@pytest.mark.parametrize("link", [None, os.symlink, os.link])
def test_the_table_is_never_written_to(program, tmp_path, link):
    source = target = save(tmp_path / "table.csv", FITTING)
    before = source.read_bytes()
    if link:
        target = tmp_path / "link.svg"
        link(source, target)
    with pytest.raises(SystemExit, match="never written to"):
        run(program, source, target)
    assert source.read_bytes() == before


def test_the_title_has_to_be_true(program, tmp_path, capsys):
    run(program, save(tmp_path / "table.csv", FITTING), tmp_path / "fits.svg")
    said = capsys.readouterr().out
    assert "Adelie: 3 of 3, 38 mm long, 18 mm deep" in said
    assert "Gentoo: 2 of 3, 46 mm long, 14 mm deep" in said
    assert "Chinstrap: 1 of 1, 50 mm long, 20 mm deep" in said
    other = {"Adelie": "Gentoo", "Gentoo": "Adelie", "Chinstrap": "Chinstrap"}
    swapped = [[other[one[0]], *one[1:]] for one in FITTING]
    assert "title isn't true" in refused(program, tmp_path, swapped)


def test_half_of_a_species_is_not_usually(program, tmp_path):
    # Now only one of two Chinstraps is long and thick.
    rows = [*FITTING, row("Chinstrap", 37, 18)]
    message = refused(program, tmp_path, rows)
    assert "it fits 1 of 2 Chinstrap penguins" in message
    without = [one for one in FITTING if one[0] != "Chinstrap"]
    assert "0 of 0 Chinstrap" in refused(program, tmp_path, without)


def mixed_up(program, tmp_path, rows):
    """The count of each pair of sizes, by the two names."""
    penguins = program.read(save(tmp_path / "table.csv", rows))
    return {pair: number for number, pair in program.compare_pairs(penguins)}


BILL = ("bill_length_mm", "bill_depth_mm")


def test_groups_that_are_far_apart_are_not_mixed_up(program, tmp_path):
    near = [row("Adelie", 30 + i, 10 + i, 180 + i, 3000 + i) for i in range(3)]
    far = [row("Gentoo", 60 + i, 20 + i, 230 + i, 6000 + i) for i in range(3)]
    counts = mixed_up(program, tmp_path, near + far)
    assert len(counts) == 6
    assert set(counts.values()) == {0}
    # One Gentoo more, among the Adelies: at 30.9, next to the ones at 30, 31 and 32.
    inside = row("Gentoo", 30.9, 10.9, 180.9, 3000.9)
    counts = mixed_up(program, tmp_path, [*near, *far, inside])
    # It counts, and so do the Adelies at 30 and 31, because it is nearest to them.
    # The one at 32 is nearer to the Adelie at 31, so it doesn't count.
    assert counts[BILL] == 3


def test_a_tie_counts_as_mixed_up(program, tmp_path):
    rows = [row("Adelie", 30, 10), row("Adelie", 40, 10), row("Gentoo", 50, 10)]
    # The one in the middle is equally near to both. The first one has only the
    # other Adelie next to it, and the Gentoo has no other Gentoo.
    assert mixed_up(program, tmp_path, rows)[BILL] == 2


def test_other_units_change_no_count(program, tmp_path):
    rows = [
        row(
            name,
            30 + i * 7 % 11,
            12 + i * 5 % 9,
            180 + i * 13 % 17,
            3000 + i * 370 % 910,
        )
        for i, name in enumerate(["Adelie", "Gentoo", "Chinstrap"] * 5)
    ]
    counts = mixed_up(program, tmp_path, rows)
    assert len(set(counts.values())) > 1
    kilograms = [[*one[:4], one[4] / 1000, one[5]] for one in rows]
    assert mixed_up(program, tmp_path, kilograms) == counts


def test_the_best_pair_comes_first(program, tmp_path):
    # Only the bill tells them apart.
    rows = [row("Adelie", 30 + i, 10 + i, 200 + i, 4000 + i) for i in range(3)]
    rows += [row("Gentoo", 60 + i, 20 + i, 200 + i, 4000 + i) for i in range(3)]
    ranking = program.compare_pairs(program.read(save(tmp_path / "table.csv", rows)))
    assert [number for number, _ in ranking] == [0, 0, 0, 0, 0, 6]
    assert ranking[-1][1] == ("flipper_length_mm", "body_mass_g")


def test_the_pair_of_the_chart_was_the_best_one(program):
    table = re.findall(r"^\| ([a-z ]+) and ([a-z ]+) \| (\d+) \|$", readme(), re.M)
    counts = {(one, other): int(number) for one, other, number in table}
    assert len(table) == len(counts) == 6
    assert {name for pair in counts for name in pair} == set(program.SIZES.values())
    chosen = program.SIZES[program.ACROSS], program.SIZES[program.UP]
    assert [pair for pair in counts if counts[pair] == min(counts.values())] == [chosen]


def test_the_saved_chart_has_every_penguin_and_the_finding(program):
    picture = committed()
    assert Counter(name for name, _ in marks(picture)) == {
        "Adelie": 151, "Chinstrap": 68, "Gentoo": 123,
    }  # fmt: skip
    assert all_of(picture, "title")[0].text == program.FINDING
    assert program.FINDING in words(picture)
    assert "342 penguins. 2 without these measurements are left out." in words(picture)
    assert "Bill length (mm)" in words(picture)
    assert "Bill depth, top to bottom (mm)" in words(picture)


def test_the_table_in_the_readme_fits_the_saved_chart():
    described = re.findall(
        r"(\w+) \(\w+\): (\d+) penguins, middle bill length ([\d.]+) mm, "
        r"middle bill depth ([\d.]+) mm",
        all_of(committed(), "desc")[0].text,
    )
    table = re.findall(
        r"^\| (\w+) \| (\d+) \| ([\d.]+) mm \| ([\d.]+) mm \| \d+ \|$", readme(), re.M
    )
    assert len(table) == 3
    assert {(name, *map(float, rest)) for name, *rest in table} == {
        (name, *map(float, rest)) for name, *rest in described
    }


def test_the_species_differ_without_color(program):
    picture = committed()
    shapes = {(name, tag(mark)) for name, mark in marks(picture)}
    assert shapes == {
        ("Adelie", "circle"), ("Chinstrap", "polygon"), ("Gentoo", "rect"),
    }  # fmt: skip
    # The legend shows the same shape next to each name.
    parts = list(picture)
    for name, shape in shapes:
        [place] = [
            number
            for number, one in enumerate(parts)
            if tag(one) == "text" and one.text.startswith(f"{name} (")
        ]
        [example] = parts[place - 1]
        assert tag(example) == shape
        assert example.get("class") is None


def test_the_text_is_readable_on_a_phone_and_in_dark_mode(program):
    picture = committed()
    _, _, width, height = picture.get("viewBox").split()
    assert int(width) <= 360  # So a phone shows it at almost its full size.
    sizes = [one.get("font-size") for one in picture.iter() if one.get("font-size")]
    assert min(map(float, sizes)) >= 13
    # Its own background and text color, so the page around it doesn't matter.
    first = next(one for one in picture if tag(one) not in ("title", "desc"))
    assert tag(first) == "rect"
    assert (first.get("width"), first.get("height")) == (width, height)
    assert first.get("fill") == "#ffffff"
    assert picture.get("fill") == "#1f2328"
    assert {one.get("fill") for one in all_of(picture, "text")} == {None}


def test_the_saved_chart_needs_nothing_from_outside():
    data = (PENGUINS / "bills.svg").read_bytes()
    assert b"\r" not in data
    found = {tag(one) for one in committed().iter()}
    assert found == {
        "svg", "title", "desc", "rect", "g", "circle", "polygon", "line", "text",
    }  # fmt: skip
    assert b"href" not in data
    assert b"url(" not in data


def test_the_same_table_gives_the_same_file(program, tmp_path):
    source = save(tmp_path / "table.csv", FITTING)
    run(program, source, tmp_path / "one.svg")
    run(program, source, tmp_path / "new" / "two.svg")
    first = (tmp_path / "one.svg").read_bytes()
    assert first == (tmp_path / "new" / "two.svg").read_bytes()


def test_the_readme_shows_the_chart_with_a_description(program):
    [alt] = re.findall(r'<img src="bills\.svg" width="\d+" alt="([^"]+)">', readme())
    for name in program.NAMES:
        assert name in alt
    assert "python examples/penguins/chart.py" in readme().splitlines()
    assert program.CHART_FILE == PENGUINS / "bills.svg"


def test_the_docs_say_that_the_chart_maker_was_used():
    guide = (ROOT / "docs" / "specialists.md").read_text(encoding="utf-8")
    [line] = [one for one in guide.splitlines() if one.startswith("| [Chart maker]")]
    assert "(../examples/penguins)" in line
    status = (ROOT / "docs" / "status.md").read_text(encoding="utf-8")
    [part] = [one for one in status.split("\n#") if one.startswith("## 13.")]
    assert "The chart maker" in part
    assert "(../examples/penguins/README.md#what-sets-the-species-apart)" in part
