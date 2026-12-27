"""Checks the model in examples/penguins with made-up rows. It trains nothing."""

import csv
import importlib.util
import math
import random
import re
import sys
from collections import Counter
from pathlib import Path
from unittest.mock import MagicMock

import pytest

ROOT = Path(__file__).parents[1]
PENGUINS = ROOT / "examples" / "penguins"
KINDS = ("Adelie", "Gentoo", "Chinstrap")
NAMES = [f"name {number}" for number in range(30)]


def load(monkeypatch, name):
    spec = importlib.util.spec_from_file_location(name, PENGUINS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, name, module)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def program(monkeypatch):
    """rows.py. Importing a package fails, also where it is installed."""
    for name in ("sklearn", "numpy", "pandas", "palmerpenguins", "threadpoolctl"):
        monkeypatch.setitem(sys.modules, name, None)
    load(monkeypatch, "clean")
    return load(monkeypatch, "rows")


def penguin(**changes):
    row = {
        "study": "PAL0708", "sample": "1", "species": "Adelie", "region": "Anvers",
        "island": "Dream", "stage": "Adult, 1 Egg Stage", "id": "N1A1",
        "clutch_complete": "Yes", "egg_date": "2007-11-11", "bill_length_mm": "39.1",
        "bill_depth_mm": "18.7", "flipper_length_mm": "181", "body_mass_g": "3750",
        "sex": "male", "delta_15_n": "8.9", "delta_13_c": "-24.6", "comments": "",
    }  # fmt: skip
    assert changes.keys() <= row.keys()
    return row | changes


def colony(nests=20):
    """Two birds in each nest. Every third nest comes again a year later, swapped."""
    rows = []
    for species in KINDS:
        for number in range(1, nests + 1):
            for bird, sex in (("A1", "female"), ("A2", "male")):
                one = penguin(species=species, id=f"N{number}{bird}", sex=sex)
                rows.append(one)
                if number % 3 == 0:
                    other = {"female": "male", "male": "female"}[sex]
                    again = {"study": "PAL0809", "island": "Biscoe", "sex": other}
                    rows.append(one | again)
    return rows


def save(path, rows):
    with path.open("w", encoding="utf-8", newline="") as file:
        table = csv.DictWriter(file, list(penguin()))
        table.writeheader()
        table.writerows(rows)
    return path


def readme():
    return (PENGUINS / "README.md").read_text(encoding="utf-8")


def section(title):
    [text] = [one for one in readme().split("\n## ") if one.partition("\n")[0] == title]
    return text.partition("\n")[2].strip()


def test_only_the_species_and_the_four_sizes_reach_the_model(program):
    expected = [1, 0, 0, 39.1, 18.7, 181, 3750]
    assert program.inputs(penguin()) == expected
    others = penguin().keys() - {"species", *program.SIZES}
    assert len(others) == 12
    changed = penguin(**dict.fromkeys(others, "something else"))
    assert program.inputs(changed) == expected
    assert program.inputs(penguin(species="Gentoo"))[:3] == [0, 1, 0]
    assert program.inputs(penguin(species="Chinstrap"))[:3] == [0, 0, 1]


def test_the_readme_names_every_column_that_is_left_out(program):
    text = section("Can a model tell the sex?")
    left_out = text.partition("**What is left out:**")[2].partition("**Rows")[0]
    names = set(re.findall(r"`([a-z0-9_]+)`", left_out))
    assert names == penguin().keys() - {"species", "sex", *program.SIZES}


def test_rows_without_a_sex_are_left_out_and_counted(program):
    rows = [
        penguin(),
        penguin(id="N1A2", sex=""),
        penguin(id="N2A1", sex=""),
        penguin(species="Gentoo", sex=""),
        penguin(species="Gentoo", id="N1A2", sex="female"),
    ]
    kept, left_out = program.with_sex(rows)
    assert kept == [rows[0], rows[4]]
    assert left_out == {"Adelie": 2, "Gentoo": 1}


def test_a_gap_stays_a_gap_and_is_counted(program):
    rows = [penguin(body_mass_g=""), penguin(bill_length_mm="", bill_depth_mm="")]
    assert program.count_gaps([*rows, penguin()]) == 3
    assert program.with_sex(rows)[0] == rows
    *others, mass = program.inputs(rows[0])
    assert math.isnan(mass)
    assert others == [1, 0, 0, 39.1, 18.7, 181]


def test_an_unknown_species_does_not_stop_it(program):
    row = penguin(species="Emperor")
    assert program.inputs(row) == [0, 0, 0, 39.1, 18.7, 181, 3750]
    assert program.parts([row], 5, "x") == [0]


def test_rows_that_may_be_the_same_bird_are_never_split(program):
    rows = colony()
    for name in NAMES:
        places = {}
        for row, part in zip(rows, program.parts(rows, 5, name), strict=True):
            number = row["id"].partition("A")[0]
            places.setdefault((row["species"], number), set()).add(part)
        assert len(places) == 60
        assert {len(parts) for parts in places.values()} == {1}


def test_the_same_nest_number_in_two_species_is_two_nests(program):
    rows = [penguin(), penguin(species="Gentoo")]
    assert len(set(map(program.nest, rows))) == 2
    rows = colony()
    parts = program.parts(rows, 5, "x")
    by_species = {
        species: [
            part for row, part in zip(rows, parts, strict=True)
            if row["species"] == species
        ]
        for species in KINDS
    }  # fmt: skip
    assert by_species["Adelie"] != by_species["Gentoo"]


def test_every_part_has_about_as_many_rows_of_each_species(program):
    rows = colony()
    for name in NAMES:
        parts = program.parts(rows, 5, name)
        for species in KINDS:
            sizes = Counter(
                part
                for row, part in zip(rows, parts, strict=True)
                if row["species"] == species
            )
            assert sorted(sizes) == [0, 1, 2, 3, 4]
            assert max(sizes.values()) - min(sizes.values()) <= 4


def test_the_order_of_the_rows_changes_no_part(program):
    rows = colony()
    before = {tuple(row.values()): part for row, part in
              zip(rows, program.parts(rows, 4, "x"), strict=True)}  # fmt: skip
    mixed = random.Random(1).sample(rows, len(rows))
    after = program.parts(mixed, 4, "x")
    assert [before[tuple(row.values())] for row in mixed] == after
    assert program.parts(mixed, 4, "y") != after


def test_a_split_has_every_row_exactly_once(program):
    rows = colony()
    checked = []
    for part in range(5):
        learn, check = program.split(rows, 5, "x", part)
        assert not set(map(program.nest, learn)) & set(map(program.nest, check))
        assert len(learn) + len(check) == len(rows)
        checked += check
    assert sorted(map(str, checked)) == sorted(map(str, rows))


@pytest.mark.parametrize("id", ["", "N1", "21A1", "N21A3", "n21A1", "N021A1", "N1A1 "])
def test_a_strange_id_stops_it(program, tmp_path, id):
    path = save(tmp_path / "table.csv", [penguin(), penguin(id=id)])
    with pytest.raises(program.CannotTrain) as stop:
        program.read(path)
    assert "row 2 " in str(stop.value)
    assert repr(id) in str(stop.value)


def test_a_wrong_table_stops_it(program, tmp_path):
    with pytest.raises(program.CannotTrain, match="examples/penguins/clean.py"):
        program.read(tmp_path / "none.csv")
    for column, value in (("sex", "Male"), ("body_mass_g", "heavy")):
        path = save(tmp_path / "table.csv", [penguin(**{column: value})])
        with pytest.raises(program.CannotTrain, match=f"row 1 .*{column}.*{value}"):
            program.read(path)
    (tmp_path / "few.csv").write_text("species,id\nAdelie,N1A1\n", encoding="utf-8")
    with pytest.raises(program.CannotTrain, match="missing column: sex, bill_length"):
        program.read(tmp_path / "few.csv")


def test_the_forest_wins_only_with_40_of_50(program):
    linear = [0.5] * 50
    assert program.choose(linear, [0.9] * 40 + [0.1] * 10) == program.FOREST
    assert program.choose(linear, [0.9] * 39 + [0.1] * 11) == program.LINEAR
    # An equal score isn't better.
    assert program.choose(linear, [0.9] * 39 + [0.5] * 11) == program.LINEAR
    assert program.compare([1, 1, 0, 2], [0, 1, 1, 1]) == (2, 1)


def test_mistakes_are_counted_by_species_and_real_sex(program):
    rows = [
        penguin(), penguin(), penguin(sex="female"),
        penguin(species="Gentoo"), penguin(species="Gentoo", sex="female"),
    ]  # fmt: skip
    guesses = ["male", "female", "female", "male", "male"]
    assert program.mistakes(rows, guesses) == {
        ("Adelie", "female"): (0, 1),
        ("Adelie", "male"): (1, 2),
        ("Gentoo", "female"): (1, 1),
        ("Gentoo", "male"): (0, 1),
    }
    assert program.count_right(rows, guesses) == 3
    assert program.share(rows, guesses) == 0.6
    wrong = program.wrong_birds([*rows, rows[4]], [*guesses, "male"])
    assert sorted(wrong.values()) == [1, 2]


def test_the_range_draws_whole_nests(program):
    rows = [row for row in colony() if row["study"] == "PAL0708"]
    right = [row["sex"] for row in rows]
    assert program.likely_range(rows, right, 200) == (1, 1)
    # One mistake in every nest: whatever nests are drawn, half is right.
    assert program.likely_range(rows, ["male"] * len(rows), 200) == (0.5, 0.5)
    # All mistakes in half of the nests: now it matters which ones are drawn.
    half = [sex if number % 4 < 2 else "wrong" for number, sex in enumerate(right)]
    low, high = program.likely_range(rows, half, 1000)
    assert 0.3 < low < 0.45 < 0.55 < high < 0.7
    order = random.Random(1).sample(range(len(rows)), len(rows))
    mixed = [rows[i] for i in order], [half[i] for i in order]
    assert program.likely_range(*mixed, 1000) == (low, high)


@pytest.mark.parametrize("final", [False, True])
def test_only_the_final_test_uses_the_test_part(program, monkeypatch, capsys, final):
    for name in ("dummy", "ensemble", "impute", "linear_model", "pipeline"):
        monkeypatch.setitem(sys.modules, f"sklearn.{name}", MagicMock())
    monkeypatch.setitem(sys.modules, "sklearn.preprocessing", MagicMock())
    monkeypatch.setitem(sys.modules, "sklearn", MagicMock())
    monkeypatch.setitem(sys.modules, "threadpoolctl", MagicMock())
    train = load(monkeypatch, "train")
    rows = colony()
    training, test = program.final_split(rows)
    aside = set(map(program.nest, test))
    assert aside
    asked = []

    def guess(name, learn, check):
        assert not aside & set(map(program.nest, learn))
        assert not set(map(program.nest, learn)) & set(map(program.nest, check))
        if aside & set(map(program.nest, check)):
            assert (learn, check) == (training, test)
            asked.append(name)
        return ["male"] * len(check)

    monkeypatch.setattr(train, "read", lambda: rows)
    monkeypatch.setattr(train, "guess", guess)
    monkeypatch.setattr(train, "SHUFFLES", 2)
    train.main(["--final"] if final else [])
    assert sorted(asked) == ([program.LINEAR, train.SIMPLEST] if final else [])
    said = capsys.readouterr().out
    assert ("Final test" in said) == final
    assert f"Test part, kept aside: {len(test)} rows" in said


def test_the_readme_compares_three_models_with_their_spread():
    text = section("Can a model tell the sex?")
    table = re.findall(
        r"^\| ([\w ]+): .* \| ([\d.]+) \| ([\d.]+) \| ([\d.]+) \|$", text, re.M
    )
    assert [name for name, *_ in table] == [
        "Simplest guess", "Linear model", "Random forest",
    ]  # fmt: skip
    for _, *scores in table:
        average, low, high = map(float, scores)
        assert 0 <= low < average < high <= 1


def test_the_rows_in_the_readme_add_up():
    text = " ".join(section("Can a model tell the sex?").split())
    [(test, test_nests)] = re.findall(r"final test: (\d+) rows from (\d+) nests", text)
    [(training, nests)] = re.findall(r"other (\d+) rows, from (\d+) nests", text)
    assert int(test) + int(training) == 333 == 344 - 11
    assert int(test_nests) + int(nests) == 140
    assert "in 11 of the 344 rows" in text
    assert "333 rows stay" in text


def test_a_person_can_train_it():
    lines = section("Do it yourself").splitlines()
    command = "python examples/penguins/train.py"
    assert command in lines
    assert f"{command} --final" in lines


def test_the_final_result_in_the_readme_adds_up():
    text = section("Can a model tell the sex?")
    results = re.findall(r"^\| ([\w ]+) \| (\d+) of (\d+) \| ([\d.]+) \|$", text, re.M)
    assert [name for name, *_ in results] == ["Linear model", "Simplest guess"]
    for _, right, total, share in results:
        assert total == "85"
        assert f"{int(right) / 85:.3f}" == share
    kinds = r"^\| (\w+) \| (female|male) \| (\d+) of (\d+) \|$"
    groups = re.findall(kinds, text, re.M)
    assert len({(species, sex) for species, sex, *_ in groups}) == len(groups) == 6
    assert sum(int(total) for *_, total in groups) == 85
    assert 85 - sum(int(wrong) for *_, wrong, _ in groups) == int(results[0][1])


def test_the_mistakes_in_training_fit_the_groups():
    text = section("Can a model tell the sex?")
    kinds = r"^\| \w+ \| (?:female|male) \| (\d+) of (\d+) \| (\d+) \|$"
    groups = [tuple(map(int, one)) for one in re.findall(kinds, text, re.M)]
    assert len(groups) == 6
    assert sum(birds for *_, birds in groups) == 248
    for wrong, total, birds in groups:
        assert wrong < total == 10 * birds


def test_the_docs_say_that_both_specialists_were_used():
    guide = (ROOT / "docs" / "specialists.md").read_text(encoding="utf-8")
    for name in ("Table model builder", "Model checker"):
        [row] = [one for one in guide.splitlines() if one.startswith(f"| [{name}]")]
        assert "Once, for [the sex of a penguin](../examples/penguins)" in row
    status = (ROOT / "docs" / "status.md").read_text(encoding="utf-8")
    [part] = [one for one in status.split("\n#") if one.startswith("## 13.")]
    assert "The table model builder and the model checker" in part
    assert "examples/penguins/README.md#can-a-model-tell-the-sex" in part
    [right] = re.findall(r"^\| Linear model \| (\d+ of 85) \|", readme(), re.M)
    assert f"right for {right}" in part
