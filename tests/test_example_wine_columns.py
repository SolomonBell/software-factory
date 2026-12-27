"""Checks the example in examples/wine-columns without packages. It trains nothing."""

import importlib.util
import json
import math
import re
import sys
import tomllib
from pathlib import Path
from unittest.mock import MagicMock

import pytest

ROOT = Path(__file__).parents[1]
HERE = ROOT / "examples" / "wine-columns"
PACKAGES = ("sklearn", "numpy", "scipy", "joblib", "threadpoolctl")
MODULES = (
    "datasets", "dummy", "linear_model", "model_selection", "pipeline",
    "preprocessing", "svm",
)  # fmt: skip


def load(patch, name):
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    patch.setitem(sys.modules, name, module)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def rules():
    """rules.py. Importing a package fails, also where it is installed."""
    with pytest.MonkeyPatch.context() as patch:
        for name in PACKAGES:
            patch.setitem(sys.modules, name, None)
        yield load(patch, "rules")


@pytest.fixture
def trainer(rules, monkeypatch, tmp_path):
    """train.py with made-up wines and guesses. It writes down what is asked."""
    for name in (*PACKAGES, *(f"sklearn.{one}" for one in MODULES)):
        monkeypatch.setitem(sys.modules, name, MagicMock())
    train = load(monkeypatch, "train")
    train.calls = []

    def make_guesser(table, alcohol):
        def guess(columns, settings, learn, check):
            train.calls.append((columns, settings, tuple(learn), tuple(check)))
            return [13.0] * len(check)

        return guess

    alcohol = MagicMock()
    alcohol.tolist.return_value = [12.0] * 178
    monkeypatch.setattr(train, "load", lambda: ("table", alcohol))
    monkeypatch.setattr(train, "make_guesser", make_guesser)
    monkeypatch.setattr(rules, "RESULT", tmp_path / "result.json")
    monkeypatch.setattr(rules, "TRIES", rules.TRIES[:3])
    return train


def test_the_kept_aside_wines_are_those_of_the_other_example(rules):
    other = (ROOT / "examples" / "wine" / "make_data.py").read_text(encoding="utf-8")
    own = (HERE / "train.py").read_text(encoding="utf-8")
    [aside] = re.findall(r"^KEPT_ASIDE = (\d+)", other, re.M)
    assert rules.KEPT_ASIDE == int(aside) == 38
    assert rules.LEARNING == 140
    for step in ("random_state=0", "numpy.roll(", ", -1, axis=1)", "stratify="):
        assert step in other
        assert step in own


def test_each_repeat_checks_every_wine_exactly_once(rules):
    for repeat in range(10):
        pairs = rules.splits(list(range(140)), 5, f"split {repeat}")
        assert sorted(i for _, check in pairs for i in check) == list(range(140))
        for learn, check in pairs:
            assert (len(learn), len(check)) == (112, 28)
            assert sorted(learn + check) == list(range(140))
    one, other = (rules.splits(list(range(140)), 5, name) for name in ("a", "b"))
    assert one != other
    assert one == rules.splits(list(range(140)), 5, "a")


def test_all_cases_get_the_same_wines_and_never_a_kept_aside_one(rules, monkeypatch):
    monkeypatch.setattr(rules, "TRIES", rules.TRIES[:3])
    calls = []

    def error(columns, settings, learn, check):
        assert not set(learn) & set(check)
        assert max(learn + check) < 140
        calls.append((columns, tuple(learn), tuple(check)))
        return 1.0

    found = rules.compare(error)
    assert all(len(scores) == 50 for scores in found["scores"].values())
    assert {name: len(all_) for name, all_ in found["chosen"].items()} == {
        "better settings": 50,
        "both": 50,
    }
    # In each split: 4 cases, 2 simple ones, 2 groups, and 2 searches of 3 x 5.
    each = 4 + 2 + 2 + 2 * 3 * 5
    assert len(calls) == 50 * each
    for start in range(0, len(calls), each):
        asked = calls[start : start + each]
        outer = [call for call in asked if len(call[2]) == 28]
        assert len(outer) == 8
        [(learn, check)] = {call[1:] for call in outer}
        assert {columns for columns, *_ in outer} >= {rules.COLUMNS, rules.ALL}
        inner = [call for call in asked if len(call[2]) != 28]
        assert len(inner) == 30
        for _, inner_learn, inner_check in inner:
            assert sorted(inner_learn + inner_check) == sorted(learn)
            assert not set(inner_learn + inner_check) & set(check)
        searches = [
            [call[1:] for call in inner if call[0] == columns]
            for columns in (rules.COLUMNS, rules.ALL)
        ]
        assert searches[0] == searches[1]


def test_the_best_settings_are_picked_and_the_earlier_ones_if_equal(rules):
    learn = list(range(20))
    best = {"C": 3, "gamma": 0.3, "epsilon": 0.3}

    def error(columns, settings, learn, check):
        return 0.4 if settings == best else 0.5

    assert rules.pick(error, rules.COLUMNS, learn, "x") == best
    assert rules.pick(lambda *_: 0.5, rules.COLUMNS, learn, "x") == rules.USUAL


def test_there_are_32_different_choices_and_the_usual_one_is_first(rules):
    assert len({tuple(one.items()) for one in rules.TRIES}) == len(rules.TRIES) == 32
    assert rules.TRIES[0] == rules.USUAL == {"C": 1, "gamma": 1, "epsilon": 0.1}


def wine(rules, **values):
    return [values.get(name, 1.0) for name in rules.COLUMNS]


def test_the_new_columns_are_worked_out_from_one_wine(rules):
    names = [name for name, *_ in rules.NEW]
    first = wine(
        rules, proline=math.e, color_intensity=6, malic_acid=math.e**2,
        flavanoids=3, total_phenols=2, alcalinity_of_ash=20, ash=2.5,
    )  # fmt: skip
    found = dict(zip(names, rules.new_columns(first), strict=True))
    assert found == pytest.approx(
        {
            "log_proline": 1,
            "log_color_intensity": math.log(6),
            "log_malic_acid": 2,
            "flavanoids_per_phenol": 1.5,
            "color_per_phenol": 3,
            "alcalinity_per_ash": 8,
        }
    )
    assert rules.new_columns(wine(rules)) == [0, 0, 0, 1, 1, 1]
    third = wine(rules, total_phenols=4, ash=0.5)
    assert rules.new_columns(third) == [0, 0, 0, 0.25, 0.25, 2]


def test_the_answer_and_the_grower_are_no_columns(rules):
    assert len(rules.COLUMNS) == 12
    assert len(rules.ALL) == len(set(rules.ALL)) == 18
    text = " ".join(rules.ALL)
    for word in ("alcohol", "grower", "class", "target"):
        assert word not in text
    with pytest.raises(ValueError):  # A 13th number, such as the alcohol.
        rules.new_columns([1.0] * 13)


@pytest.mark.parametrize("bad", [0, -1, math.nan, math.inf])
def test_a_value_that_cannot_be_used_stops_with_its_name(rules, bad):
    for name in {name for _, _, used, _ in rules.NEW for name in used}:
        with pytest.raises(rules.CannotScore, match=f"^{name} is"):
            rules.new_columns(wine(rules, **{name: bad}))
    # This one isn't used by a new column.
    assert rules.new_columns(wine(rules, hue=bad)) == [0, 0, 0, 1, 1, 1]


def test_a_lead_counts_only_if_its_whole_range_is_above_zero(rules):
    # The differences are 0 and 0.2, 25 times each. Their spread is 0.1 x sqrt(50/49).
    usual, moving = [0.5] * 50, [0.5, 0.3] * 25
    half = 2.594 * 0.1 * math.sqrt(50 / 49) * math.sqrt(0.02 + 0.25)
    found = rules.lead(moving, usual)
    assert found == pytest.approx((0.1, 0.1 - half, 0.1 + half))
    scores = {
        "as it is": usual,
        "new columns": moving,  # Its range includes 0.
        "better settings": [0.45, 0.449] * 25,
        "both": usual,
        "straight line": [0.1, 0.101] * 25,
    }
    assert rules.helped(scores) == ["better settings", "straight line"]
    assert rules.winner(scores) == "better settings"
    assert "is better than" in rules.about_the_line(scores)
    scores["both"] = [0.44, 0.441] * 25
    assert rules.winner(scores) == "both"
    # If only the straight line helps, the case for the final test stays the same.
    scores |= {"better settings": usual, "both": [0.6, 0.601] * 25}
    assert rules.winner(scores) == "as it is"
    scores["straight line"] = usual
    assert rules.helped(scores) == []
    assert "too close to call" in rules.about_the_line(scores)
    scores["straight line"] = [0.6, 0.601] * 25
    assert "is worse than" in rules.about_the_line(scores)


def test_without_final_the_kept_aside_wines_are_left_alone(trainer, tmp_path, capsys):
    trainer.main([])
    assert max(max(learn + check) for *_, learn, check in trainer.calls) == 139
    assert "38 test wines weren't used" in capsys.readouterr().out
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("best", ["as it is", "both"])
def test_with_final_each_model_checks_them_once(
    trainer, rules, monkeypatch, tmp_path, best
):
    monkeypatch.setattr(rules, "winner", lambda scores: best)
    trainer.main(["--final"])
    assert max(max(learn) for *_, learn, _ in trainer.calls) == 139
    tested = [call for call in trainer.calls if max(call[3]) > 139]
    assert all(call[2:] == tested[0][2:] for call in tested)
    assert tested[0][2:] == (tuple(range(140)), tuple(range(140, 178)))
    asked = [(columns, settings) for columns, settings, *_ in tested]
    first = [(rules.ALL, rules.USUAL)] if best == "both" else []
    assert asked == [
        *first,
        (rules.COLUMNS, rules.USUAL),
        (rules.COLUMNS, {"alpha": 1}),
        (rules.COLUMNS, {}),
    ]
    saved = json.loads((tmp_path / "result.json").read_text(encoding="utf-8"))
    assert saved["winner"] == best
    assert "Final test of" in rules.show(saved)
    # And never a second time.
    before = len(trainer.calls)
    with pytest.raises(SystemExit, match="already done"):
        trainer.main(["--final"])
    assert len(trainer.calls) == before


def packages(folder):
    text = (ROOT / "examples" / folder / "requirements.txt").read_text(encoding="utf-8")
    return [line for line in text.splitlines() if line and not line.startswith("#")]


def test_the_packages_are_fixed_and_not_those_of_the_factory():
    lines = packages("wine-columns")
    assert lines == packages("wine")
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert tomllib.loads(text)["project"]["dependencies"] == []
    for line in lines:
        assert re.fullmatch(r"[a-z0-9-]+==[0-9.]+", line)  # So also no other index.
        assert line.partition("==")[0] not in text


@pytest.fixture(scope="module")
def result():
    return json.loads((HERE / "result.json").read_text(encoding="utf-8"))


def readme():
    return (HERE / "README.md").read_text(encoding="utf-8")


def flat(text):
    return " ".join(text.split())


def rows(part, cells):
    """The rows of the table in one part of the README, without its first two lines."""
    text = readme().split(f"\n## {part}\n")[1].split("\n## ")[0]
    lines = [line for line in text.splitlines() if line.startswith("|")][2:]
    found = [[cell.strip() for cell in line.split("|")[1:-1]] for line in lines]
    assert found and all(len(row) == cells for row in found)
    return found


def average(numbers):
    return f"{sum(numbers) / len(numbers):.3f}"


def test_the_saved_result_is_complete(rules, result):
    scores = result["scores"]
    assert set(scores) == {*rules.CASES, *rules.SIMPLE, *rules.GROUPS}
    assert all(len(errors) == 50 for errors in scores.values())
    assert set(result["chosen"]) == {"better settings", "both"}
    for choices in result["chosen"].values():
        assert len(choices) == 50
        assert all(settings in rules.TRIES for settings in choices)
    assert result["winner"] == rules.winner(scores)
    assert list(result["final"]) == [
        *dict.fromkeys((result["winner"], "as it is")),
        "straight line",
        "simplest guess",
    ]
    assert len(result["alcohol"]) == 38
    assert all(len(one["guesses"]) == 38 for one in result["final"].values())


def test_the_answer_is_in_the_first_lines_of_the_readme(rules, result):
    first = flat(readme().split("\n\n")[1])
    scores = result["scores"]
    # Another result needs another first sentence, and another test here.
    assert not [name for name in rules.helped(scores) if name in rules.CASES]
    assert first.startswith("**No, nothing helped more than luck.**")
    best = min(rules.CASES, key=lambda name: sum(scores[name]))
    assert best == "both"
    assert "new columns and better settings together" in first
    lead, low, high = rules.leads(scores)[best]
    before, after = average(scores["as it is"]), average(scores[best])
    assert f"only {lead:.3f} smaller, from {before} to {after}" in first
    assert f"between {low:+.3f} and {high:+.3f}" in first


def test_the_scores_and_their_spread_in_the_readme_are_the_saved_ones(rules, result):
    scores, ranges = result["scores"], rules.leads(result["scores"])
    expected = []
    for name in (*("simplest guess", "straight line"), *rules.CASES):
        errors, more = scores[name], ["", ""]
        if name in ranges:
            lead, low, high = ranges[name]
            more = [f"{lead:+.3f}", f"{low:+.3f} to {high:+.3f}"]
        numbers = [average(errors), f"{min(errors):.3f}", f"{max(errors):.3f}"]
        expected.append([name, *numbers, *more])
    found = rows("What came out", 6)
    for row in found:
        row[0] = row[0].strip("*").partition(":")[0].lower()
    assert found == expected
    text = flat(readme())
    assert rules.about_the_line(scores).lower() in text.replace("**", "").lower()
    logarithms, ratios = (average(scores[name]) for name in rules.GROUPS)
    assert f"{logarithms} with just the logarithms, and {ratios} with just" in text


def test_the_chosen_settings_in_the_readme_are_the_saved_ones(rules, result):
    usual = {"C": 1, "gamma": 0.3, "epsilon": 0.1}
    counts = []
    for choices in result["chosen"].values():
        assert max(choices, key=choices.count) == usual
        counts.append(choices.count(usual))
    text = flat(readme())
    assert "The most common choice was C 1, gamma 0.3 and epsilon 0.1" in text
    assert f"won {counts[0]} of 50 times with the old columns and {counts[1]}" in text
    edge = [
        settings
        for choices in result["chosen"].values()
        for settings in choices
        if settings["C"] in (0.3, 10) or settings["gamma"] in (0.1, 3)
    ]
    assert f"In {len(edge)} of 100 searches, the chosen C or gamma" in text
    assert f"**{len(rules.TRIES)} choices of settings in each search.**" in text


def test_the_final_scores_in_the_readme_are_the_saved_ones(rules, result):
    found = [[row[0].lower(), row[1]] for row in rows("The final test", 2)]
    assert found == [
        [name, f"{rules.average_error(result['alcohol'], one['guesses']):.3f}"]
        for name, one in result["final"].items()
    ]


def test_every_new_column_and_its_reason_is_in_the_readme(rules):
    found = rows("The six new columns", 3)
    expected = []
    for name, group, used, reason in rules.NEW:
        if group == rules.LOGARITHM:
            how = f"logarithm of `{used[0]}`"
        else:
            how = f"`{used[0]}` / `{used[1]}`"
        expected.append([f"`{name}`", how, reason])
    assert found == expected


def test_the_saved_result_can_be_shown_again(rules, result, capsys):
    rules.main()
    text = capsys.readouterr().out
    assert text == rules.show(result) + "\n"
    assert "Helped more than luck: nothing" in text


def test_the_readme_explains_the_words_and_what_to_be_careful_about():
    text = flat(readme())
    for words in ("**A column** is", "**A setting** is", "**C** says"):
        assert words in text
    assert "**gamma** says" in text
    assert "**epsilon** says" in text
    # The kept-aside wines were used before, by the first wine example.
    assert "These 38 wines were tested before" in text
    other = (ROOT / "examples" / "wine" / "README.md").read_text(encoding="utf-8")
    for score in ("0.4488", "0.4548", "0.4584"):
        assert score in text
        assert score in other
    assert "No Mac, no Windows and no graphics card was tried" in text
    assert "https://doi.org/10.24432/C5PC7J" in text
    assert "CC BY 4.0" in text


def test_every_file_and_command_of_the_readme_exists():
    names = [row[0].strip("`") for row in rows("The files", 2)]
    there = {one.name for one in HERE.iterdir() if one.is_file()}
    assert set(names) == there - {"README.md"}
    for command in (
        "pip install -r examples/wine-columns/requirements.txt",
        "python examples/wine-columns/train.py",
        "python examples/wine-columns/train.py --final",
        "python examples/wine-columns/rules.py",
    ):
        assert command in readme().splitlines()


def test_the_example_is_linked():
    main = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "(examples/wine-columns/README.md)" in main
    guide = (ROOT / "docs" / "using-it.md").read_text(encoding="utf-8")
    assert "(../examples/wine-columns)" in guide
