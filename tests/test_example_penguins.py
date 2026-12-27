"""Checks the example in examples/penguins with made-up rows, without its package."""

import csv
import importlib.util
import os
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
PENGUINS = ROOT / "examples" / "penguins"
LINK = "examples/penguins/README.md"

spec = importlib.util.spec_from_file_location("clean_penguins", PENGUINS / "clean.py")
program = importlib.util.module_from_spec(spec)
spec.loader.exec_module(program)

ADELIE = "Adelie Penguin (Pygoscelis adeliae)"
GENTOO = "Gentoo penguin (Pygoscelis papua)"
CHINSTRAP = "Chinstrap penguin (Pygoscelis antarctica)"
HEADER = (
    "study,sample,species,region,island,stage,id,clutch_complete,egg_date,"
    "bill_length_mm,bill_depth_mm,flipper_length_mm,body_mass_g,sex,"
    "delta_15_n,delta_13_c,comments"
)
STAGE = "Adult, 1 Egg Stage"


@pytest.fixture(autouse=True)
def no_packages(monkeypatch):
    """Importing them fails, also where they are installed."""
    monkeypatch.setitem(sys.modules, "palmerpenguins", None)
    monkeypatch.setitem(sys.modules, "pandas", None)


def raw(**changes):
    row = {
        "study": "PAL0708", "sample": "1", "species": ADELIE, "region": "Anvers",
        "island": "Dream", "stage": STAGE, "id": "N1A1", "clutch_complete": "Yes",
        "egg_date": "2007-11-11", "bill_length_mm": "39.10", "bill_depth_mm": "18",
        "flipper_length_mm": "181", "body_mass_g": "3750", "sex": "MALE",
        "delta_15_n": "8.94956", "delta_13_c": "-24.69454", "comments": "Fine.",
    }  # fmt: skip
    assert changes.keys() <= row.keys()
    return list((row | changes).values())


def save(path, rows, header=program.RAW, end="\n", encoding="utf-8"):
    with path.open("w", encoding=encoding, newline="") as file:
        csv.writer(file, lineterminator=end).writerows([header, *rows])
    return path


def run(source, target):
    program.main(["--from", str(source), "--to", str(target)])


def refused(tmp_path, rows, **options):
    """What the program says when it stops. It must not write anything."""
    target = tmp_path / "clean.csv"
    with pytest.raises(SystemExit) as stop:
        run(save(tmp_path / "raw.csv", rows, **options), target)
    assert not target.exists()
    return stop.value.code


def numbers(text):
    """The report's numbers by the text in front of them."""
    return {
        name.strip(): int(count)
        for name, count in re.findall(r"^(.+?) +(\d+)$", text, re.M)
    }


def readme():
    return (PENGUINS / "README.md").read_text(encoding="utf-8")


def section(title):
    [text] = [one for one in readme().split("\n## ") if one.partition("\n")[0] == title]
    return text.partition("\n")[2].strip()


MESSY = [
    raw(),
    raw(id="N1A2", species=GENTOO, sex="FEMALE", comments="NA"),
    raw(study="PAL0809", species=CHINSTRAP, egg_date=" 2008-11-01 "),
    raw(id="N2A1", **dict.fromkeys(sorted(program.SIZES), "NA"), sex="NA"),
    raw(),
]


def test_messy_rows_give_exactly_the_expected_table(tmp_path):
    target = tmp_path / "new" / "clean.csv"
    run(save(tmp_path / "raw.csv", MESSY), target)
    start, end = f'Anvers,Dream,"{STAGE}"', "8.94956,-24.69454"
    assert target.read_bytes().decode() == (
        f"{HEADER}\n"
        f"PAL0708,1,Adelie,{start},N1A1,Yes,2007-11-11,39.10,18,181,3750,male,{end},Fine.\n"
        f"PAL0708,1,Gentoo,{start},N1A2,Yes,2007-11-11,39.10,18,181,3750,female,{end},\n"
        f"PAL0809,1,Chinstrap,{start},N1A1,Yes,2008-11-01,39.10,18,181,3750,male,{end},Fine.\n"
        f"PAL0708,1,Adelie,{start},N2A1,Yes,2007-11-11,,,,,,{end},Fine.\n"
    )


def test_the_report_counts_every_rule_and_adds_up(tmp_path, capsys):
    run(save(tmp_path / "raw.csv", MESSY), tmp_path / "clean.csv")
    assert numbers(capsys.readouterr().out) == {
        "Rows in": 5,
        "removed: exact copy of an earlier row": 1,
        "Rows out": 4,
        "columns renamed": 17,
        "values with spaces around them removed": 1,
        "NA turned into an empty value": 6,
        "species shortened": 5,
        "sex written in small letters": 4,
        "dates changed": 0,
    }


def test_a_report_that_does_not_add_up_is_refused():
    _, counts = program.clean(program.RAW, MESSY)
    with pytest.raises(program.CannotClean, match="5 in, 1 removed, 3 out"):
        program.report(5, 3, counts)


def test_cleaning_the_clean_table_changes_nothing(tmp_path, capsys):
    first, second = tmp_path / "first.csv", tmp_path / "second.csv"
    run(save(tmp_path / "raw.csv", MESSY), first)
    capsys.readouterr()
    run(first, second)
    assert second.read_bytes() == first.read_bytes()
    counts = numbers(capsys.readouterr().out)
    assert (counts.pop("Rows in"), counts.pop("Rows out")) == (4, 4)
    assert len(counts) == 7
    assert set(counts.values()) == {0}


def test_the_raw_table_stays_the_same(tmp_path):
    source = save(tmp_path / "raw.csv", MESSY)
    before = source.read_bytes()
    run(source, tmp_path / "clean.csv")
    assert source.read_bytes() == before


@pytest.mark.parametrize("link", [None, os.symlink, os.link])
def test_the_raw_table_can_not_be_the_output(tmp_path, link):
    source = target = save(tmp_path / "raw.csv", MESSY)
    before = source.read_bytes()
    if link:
        target = tmp_path / "link.csv"
        link(source, target)
    with pytest.raises(SystemExit, match="never written to"):
        run(source, target)
    assert source.read_bytes() == before


def test_the_table_in_the_package_is_the_default_and_never_the_output(
    tmp_path, monkeypatch, capsys
):
    # A made-up package. Loading it would fail, so this shows that nothing loads it.
    package = tmp_path / "palmerpenguins"
    (package / "data").mkdir(parents=True)
    (package / "__init__.py").write_text("raise RuntimeError", encoding="utf-8")
    packaged = save(package / "data" / "penguins-raw.csv", MESSY)
    before = packaged.read_bytes()
    monkeypatch.delitem(sys.modules, "palmerpenguins")
    monkeypatch.syspath_prepend(tmp_path)

    program.main(["--to", str(tmp_path / "clean.csv")])
    assert numbers(capsys.readouterr().out)["Rows in"] == 5
    other = save(tmp_path / "other.csv", MESSY[:1])
    for arguments in ([], ["--from", str(other)]):
        with pytest.raises(SystemExit, match="never written to"):
            program.main([*arguments, "--to", str(packaged)])
    assert packaged.read_bytes() == before


def test_a_missing_package_is_explained(tmp_path):
    with pytest.raises(SystemExit) as stop:
        program.main(["--to", str(tmp_path / "clean.csv")])
    assert "pip install -r examples/penguins/requirements.txt" in stop.value.code


@pytest.mark.parametrize(
    ("column", "value"),
    [
        ("egg_date", "03/04/2008"),
        ("egg_date", "2008-02-30"),
        ("egg_date", "20081103"),
        ("sex", "."),
        ("species", "Emperor"),
        ("island", "unknown"),
        ("region", "-"),
        ("stage", "?"),
        ("clutch_complete", "maybe"),
        ("body_mass_g", "0"),
        ("bill_depth_mm", "-1"),
        ("bill_length_mm", "39,1"),
        ("flipper_length_mm", "nan"),
        ("flipper_length_mm", "1_81"),
        ("delta_13_c", "inf"),
        ("sample", "one"),
    ],
)
def test_a_value_that_no_rule_knows_stops_it(tmp_path, column, value):
    message = refused(tmp_path, [raw(id="N9A9"), raw(**{column: value})])
    assert "row 2 " in message
    assert column in message
    assert repr(value) in message


@pytest.mark.parametrize("column", ["study", "id"])
@pytest.mark.parametrize("gap", ["NA", "", " "])
def test_a_row_without_a_name_stops_it(tmp_path, column, gap):
    assert f"{column} is empty" in refused(tmp_path, [raw(**{column: gap})])


def test_two_different_rows_for_one_penguin_stop_it(tmp_path):
    message = refused(tmp_path, [raw(), raw(body_mass_g="3800")])
    assert "row 2 " in message
    assert "study PAL0708 already has another row for N1A1" in message


def test_rows_that_differ_only_in_spelling_are_copies():
    same = raw(species=ADELIE.upper(), sex=" male ")
    rows, counts = program.clean(program.RAW, [raw(), same])
    assert len(rows) == 1
    assert counts[program.COPIES] == 1


def test_a_table_with_only_a_header(tmp_path):
    target = tmp_path / "clean.csv"
    run(save(tmp_path / "raw.csv", []), target)
    assert target.read_text(encoding="utf-8") == f"{HEADER}\n"


def test_an_empty_file_stops_it(tmp_path):
    (tmp_path / "raw.csv").touch()
    with pytest.raises(SystemExit, match="the file is empty"):
        run(tmp_path / "raw.csv", tmp_path / "clean.csv")


def test_other_columns_stop_it(tmp_path):
    names = program.RAW
    missing = refused(tmp_path, [raw()[:-1]], header=names[:-1])
    assert "missing column: Comments" in missing
    extra = refused(tmp_path, [[*raw(), "x"]], header=[*names, "Color"])
    assert "unknown column: 'Color'" in extra
    assert "missing" not in extra
    swapped = refused(tmp_path, [raw()], header=names[::-1])
    assert "another order" in swapped


def test_a_row_with_too_few_values_stops_it(tmp_path):
    assert "16 values instead of 17" in refused(tmp_path, [raw()[:-1]])


def test_commas_accents_and_windows_files(tmp_path):
    rows = [raw(comments='Café, "Zoë"')]
    windows = save(tmp_path / "w.csv", rows, end="\r\n", encoding="utf-8-sig")
    run(windows, tmp_path / "clean.csv")
    data = (tmp_path / "clean.csv").read_bytes()
    assert b"\r" not in data
    [_, row] = csv.reader(data.decode("utf-8").splitlines())
    assert row[-1] == 'Café, "Zoë"'
    assert row[5] == STAGE


def test_the_requirements_have_exact_versions():
    text = (PENGUINS / "requirements.txt").read_text(encoding="utf-8")
    packages = [line for line in text.splitlines() if line and not line.startswith("#")]
    assert "palmerpenguins==0.1.6" in packages
    assert [one for one in packages if not re.fullmatch(r"[\w-]+==[\d.]+", one)] == []
    names = [one.partition("==")[0].lower() for one in packages]
    assert len(names) == len(set(names))


def test_the_clean_table_is_not_committed():
    assert "data/" in (PENGUINS / ".gitignore").read_text("utf-8").splitlines()
    assert program.CLEAN_FILE == PENGUINS / "data" / "penguins.csv"


def test_the_readme_names_the_source_and_its_license():
    text = section("The data")
    assert "https://allisonhorst.github.io/palmerpenguins/" in text
    assert "https://doi.org/10.1371/journal.pone.0090081" in text
    assert "Gorman KB, Williams TD, Fraser WR (2014)" in text
    assert "**License of the data:** [CC0](" in text


def test_the_numbers_in_the_readme_fit_together():
    report = numbers(section("What came out"))
    assert (
        report["Rows in"] == report["Rows out"] + report[f"removed: {program.COPIES}"]
    )
    assert [rule for rule in program.RULES if rule not in report] == []
    wrong = section("What was wrong")
    changed = [int(one) for one in re.findall(r"\| (\d+) (?:columns|values) \|", wrong)]
    assert changed == [report[rule] for rule in program.RULES if report[rule]]
    gaps = dict(re.findall(r"^\| `(\w+)` \| (\d+) \|$", wrong, re.M))
    assert gaps.keys() <= set(program.CLEAN)
    assert sum(map(int, gaps.values())) == report[program.GAPS]
    assert report[program.LOWERED] == report["Rows in"] - int(gaps["sex"])
    species = re.findall(
        r"^\| `(\w+)` \| Pygoscelis \w+ \| (\d+) \|$",
        section("What was left alone"),
        re.M,
    )
    assert {name for name, _ in species} == set(program.SPECIES.values())
    assert sum(int(count) for _, count in species) == report["Rows in"]


def test_a_person_can_repeat_it():
    lines = section("Do it yourself").splitlines()
    for command in (program.INSTALL, "python examples/penguins/clean.py"):
        assert command in lines


def test_the_readme_names_the_python_that_the_packages_need():
    before_the_commands = section("Do it yourself").partition("```")[0]
    assert "Python 3.12 or newer" in before_the_commands


def test_the_docs_say_that_the_data_cleaner_was_used():
    main_readme = (ROOT / "README.md").read_text(encoding="utf-8")
    lines = main_readme.splitlines()
    [example] = [one for one in lines if one.startswith(f"| [Penguins]({LINK})")]
    assert "Data cleaner" in example
    [phase] = [one for one in lines if one.startswith("| 13. ")]
    assert "(docs/specialists.md#the-list)" in phase.split("|")[2]
    guide = (ROOT / "docs" / "specialists.md").read_text(encoding="utf-8")
    [row] = [one for one in guide.splitlines() if one.startswith("| [Data cleaner]")]
    assert "(../examples/penguins)" in row
    status = (ROOT / "docs" / "status.md").read_text(encoding="utf-8")
    [part] = [one for one in status.split("\n#") if one.startswith("## 13.")]
    assert f"(../{LINK})" in part
