"""Checks the example in examples/digit-network without packages. It trains nothing."""

import importlib.util
import json
import re
import sys
import tomllib
from pathlib import Path
from unittest.mock import MagicMock
from xml.etree import ElementTree

import pytest

ROOT = Path(__file__).parents[1]
NETWORK = ROOT / "examples" / "digit-network"
PACKAGES = ("sklearn", "numpy", "scipy", "joblib", "threadpoolctl")


def load(patch, name):
    spec = importlib.util.spec_from_file_location(name, NETWORK / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    patch.setitem(sys.modules, name, module)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def program():
    """scoring.py. Importing a package fails, also where it is installed."""
    with pytest.MonkeyPatch.context() as patch:
        for name in PACKAGES:
            patch.setitem(sys.modules, name, None)
        yield load(patch, "scoring")


@pytest.fixture(scope="module")
def result():
    return json.loads((NETWORK / "result.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def ahead(program, result):
    """The advantage and its range. It takes a moment, so only once."""
    answers = result["network"]["answers"]
    return program.advantage(result["digits"], answers, result["vectors"]["answers"])


@pytest.fixture
def quick(program, monkeypatch):
    monkeypatch.setattr(program, "DRAWS", 200)


def readme():
    return (NETWORK / "README.md").read_text(encoding="utf-8")


def flat(text):
    return " ".join(text.split())


def test_the_blocks_cover_the_learning_part_exactly_once(program):
    blocks = program.blocks()
    assert [len(check) for _, check in blocks] == [288, 288, 287, 287, 287]
    assert [i for _, check in blocks for i in check] == list(range(1437))
    for learn, check in blocks:
        assert not set(learn) & set(check)
        assert sorted(learn + check) == list(range(1437))


def test_choosing_never_touches_the_test_part(program):
    # The test part has no digits at all here.
    digits = [i % 10 for i in range(1437)]
    asked = []

    def read(candidate, seed, learn, check):
        asked.append((candidate["name"], seed))
        assert not set(learn) & set(check)
        assert max(learn + check) < 1437
        wrong = candidate["wrong"] if seed == 2 else 0
        return [-1] * wrong + [digits[i] for i in check[wrong:]]

    candidates = [{"name": n, "wrong": w} for n, w in (("a", 3), ("b", 1), ("c", 1))]
    best, scores = program.choose(candidates, read, digits)
    assert scores == [1434, 1436, 1436]
    assert best["name"] == "b"  # The earlier one of two equal ones.
    assert asked == [(name, seed) for name in "abc" for seed in range(5)]


def test_the_final_test_gives_both_models_the_same_pictures(program):
    calls = []

    def read(candidate, seed, learn, check):
        calls.append((candidate, seed))
        assert learn == list(range(1437))
        assert check == list(range(1437, 1797))
        return [seed], "same"

    trainings, simple = program.final("network", "vectors", read)
    assert calls == [*(("network", seed) for seed in range(10)), ("vectors", 0)]
    assert [answers for answers, _ in trainings] == [[seed] for seed in range(10)]
    assert simple == ([0], "same")


def test_the_final_test_stops_if_a_model_got_something_else(program):
    with pytest.raises(program.CannotScore, match="same pictures"):
        program.final("network", "vectors", lambda name, *_: ([0], name))


def test_the_split_is_the_one_of_the_other_example(program):
    other = (ROOT / "examples" / "digits" / "make_data.py").read_text(encoding="utf-8")
    [aside] = re.findall(r"^KEPT_ASIDE = (\d+)", other, re.M)
    assert program.KEPT_ASIDE == int(aside) == 360
    assert program.PICTURES - program.LEARNING == 360


def test_a_second_final_test_is_refused(program, tmp_path):
    path = tmp_path / "result.json"
    program.refuse_twice(path)
    program.save({"a": 1}, path)
    with pytest.raises(program.CannotScore, match="already done"):
        program.refuse_twice(path)
    assert [one.name for one in tmp_path.iterdir()] == ["result.json"]


@pytest.fixture
def trainer(program, quick, monkeypatch, tmp_path):
    """train.py with made-up models. It writes down which pictures they get."""
    for name in (*PACKAGES, "sklearn.datasets", "sklearn.svm"):
        monkeypatch.setitem(sys.modules, name, MagicMock())
    load(monkeypatch, "network")
    train = load(monkeypatch, "train")
    digits = [i % 10 for i in range(1797)]
    train.calls = []

    def make_reader(pictures, digits):
        def read(candidate, seed, learn, check):
            assert not set(learn) & set(check)
            train.calls.append(("width" in candidate, tuple(learn), tuple(check)))
            answers = [digits[i] for i in check]
            answers[0] = 9 if "width" in candidate else answers[0]
            return answers, "same"

        return read

    monkeypatch.setattr(train, "load", lambda: ([[0.0, 0.5, 1.0]] * 1797, digits))
    monkeypatch.setattr(train, "check_network", lambda *_: train.calls.append("checks"))
    monkeypatch.setattr(train, "count_values", lambda width: 7)
    monkeypatch.setattr(train, "make_reader", make_reader)
    monkeypatch.setattr(program, "draw", lambda result: "a drawing")
    monkeypatch.setattr(program, "RESULT", tmp_path / "result.json")
    monkeypatch.setattr(program, "DRAWING", tmp_path / "wrong.svg")
    return train


def test_without_final_the_program_leaves_the_test_part_alone(
    trainer, tmp_path, capsys
):
    trainer.main([])
    # The checks of the network come before every training.
    assert trainer.calls[0] == "checks"
    assert len(trainer.calls) == 1 + 5 * (4 + 3)
    assert max(max(learn + check) for _, learn, check in trainer.calls[1:]) == 1436
    assert "test pictures weren't used" in capsys.readouterr().out
    assert not list(tmp_path.iterdir())


def test_with_final_the_test_part_is_used_once_by_each_training(
    trainer, tmp_path, capsys
):
    trainer.main(["--final"])
    tested = [call for call in trainer.calls[1:] if max(call[2]) > 1436]
    assert trainer.calls[-11:] == tested
    assert [network for network, *_ in tested] == [True] * 10 + [False]
    assert len({(learn, check) for _, learn, check in tested}) == 1
    saved = json.loads((tmp_path / "result.json").read_text(encoding="utf-8"))
    assert saved["pictures"] == {"1437": "0 8 16"}
    assert (tmp_path / "wrong.svg").read_text(encoding="utf-8") == "a drawing"
    assert "Final test: 360 pictures" in capsys.readouterr().out
    # And never a second time.
    before = len(trainer.calls)
    with pytest.raises(SystemExit, match="already done"):
        trainer.main(["--final"])
    assert len(trainer.calls) == before


def test_the_advantage_is_better_worse_or_as_good(program, quick):
    digits = [i % 10 for i in range(360)]
    good, bad = list(digits), [(digit + 1) % 10 for digit in digits]
    half = good[:180] + bad[180:]
    other_half = bad[:180] + good[180:]

    assert program.advantage(digits, [good] * 10, bad) == (100, 100, 100)
    average, low, high = program.advantage(digits, [good] * 9 + [bad], half)
    assert average == pytest.approx(40)  # 90% right, next to 50%.
    assert 0 < low < 40 < high
    assert program.verdict(low, high) == "better"
    average, low, high = program.advantage(digits, [half] * 10, good)
    assert average == -50
    assert program.verdict(low, high) == "worse"
    equal = program.advantage(digits, [half] * 10, other_half)
    assert equal[0] == 0
    assert equal[1] < 0 < equal[2]
    assert program.verdict(*equal[1:]) == "as good, as far as 360 pictures can tell"
    assert program.advantage(digits, [half] * 10, other_half) == equal
    # A range that only touches 0 is no proof.
    assert program.verdict(0, 1) == program.verdict(-1, 0) == program.EQUAL


def test_mix_ups_are_counted_over_all_trainings(program):
    digits = "33489"
    trainings = ["38499", "88998", "33489"]
    # 3 as 8 three times, 8 as 9 twice, and 4 as 9 and 9 as 8 once each.
    assert program.mix_ups(digits, trainings) == [
        (3, 8, 3), (8, 9, 2), (4, 9, 1), (9, 8, 1),
    ]  # fmt: skip
    assert program.by_digit(digits, trainings) == {
        3: (1, 2),
        4: (pytest.approx(2 / 3), 1),
        8: (pytest.approx(1 / 3), 1),
        9: (pytest.approx(2 / 3), 1),
    }


def test_the_pictures_that_are_wrong_most_often_are_chosen(program):
    # The first is never wrong, the second once of four times, the third always.
    trainings = ["120", "130", "128", "129"]
    chosen = program.often_wrong("125", trainings)
    assert chosen == [(1439, 5, 0, 4)]
    chosen = program.often_wrong("125", ["725", "625", "125", "125"])
    assert chosen == [(1437, 1, 6, 2)]  # 6 and 7 are equally common.
    # None is wrong in half of the trainings, so the worst ones are taken.
    chosen = program.often_wrong("12", ["13", "12", "72"])
    assert chosen == [(1437, 1, 7, 1), (1438, 2, 3, 1)]
    assert len(program.often_wrong("1" * 20, ["2" * 20])) == 12


def test_the_saved_result_is_complete(program, result):
    answers = result["network"]["answers"]
    assert len(answers) == 10
    for each in (*answers, result["digits"], result["vectors"]["answers"]):
        assert re.fullmatch(r"[0-9]{360}", each)
    assert len(set(answers)) > 1  # Other random numbers gave other networks.
    marks = {result[model]["fingerprint"] for model in ("network", "vectors")}
    assert len(marks) == 1
    for model, count in (("network", 4), ("vectors", 3)):
        choices = result[model]["choices"]
        assert len(choices) == count
        best = max(choices, key=lambda one: one["right"])
        assert result[model]["chosen"].items() <= best.items()


def test_the_verdict_is_in_the_first_lines_of_the_readme(program, ahead):
    word = program.verdict(*ahead[1:])
    first = flat(readme().split("\n\n")[1])
    assert word.partition(",")[0] in first
    others = {"better than", "worse than", "as good as"}
    said = {other for other in others if f"network is {other}" in first}
    assert said == {f"{word.partition(',')[0]} {'as' if ',' in word else 'than'}"}
    if word != program.BETTER:
        assert "the simple model is the better choice" in first


def test_the_scores_and_their_spread_in_the_readme_are_the_saved_ones(
    program, result, ahead
):
    digits = result["digits"]
    scores = [program.count_right(digits, one) for one in result["network"]["answers"]]
    simple = program.count_right(digits, result["vectors"]["answers"])
    found = re.findall(
        r"^\| ([^|]+) \| ([\d.]+) of 360 \| ([\d.]+)% \|$", readme(), re.M
    )
    values = (simple, sum(scores) / 10, min(scores), max(scores))
    names = (
        "Support vectors",
        "Network, average of 10 trainings",
        "Network, lowest",
        "Network, highest",
    )
    assert found == [
        (name, f"{value:g}", f"{value / 3.6:.1f}")
        for name, value in zip(names, values, strict=True)
    ]
    average, low, high = (f"{value:+.2f}" for value in ahead)
    assert f"**{average} points**, with a range from {low} to {high}" in flat(readme())


def test_the_mix_ups_in_the_readme_are_the_saved_ones(program, result):
    digits, trainings = result["digits"], result["network"]["answers"]
    found = re.findall(r"^\| (\d) read as (\d) \| ([\d.]+) \|$", readme(), re.M)
    assert len(found) == 5
    assert found == [
        (str(digit), str(answer), f"{count / 10:.1f}")
        for digit, answer, count in program.mix_ups(digits, trainings)[:5]
    ]
    rows = re.findall(r"^\| (\d) \| ([\d.]+) \| (\d+) \| (\d+) \|$", readme(), re.M)
    simple = program.by_digit(digits, [result["vectors"]["answers"]])
    assert rows == [
        (str(digit), f"{right:.1f}", f"{simple[digit][0]:g}", str(total))
        for digit, (right, total) in program.by_digit(digits, trainings).items()
    ]
    assert len(rows) == 10


def test_the_drawing_shows_pictures_that_were_read_wrong(program, result):
    drawing = (NETWORK / "wrong.svg").read_text(encoding="utf-8")
    assert drawing == program.draw(result)
    picture = ElementTree.fromstring(drawing)
    svg = "{http://www.w3.org/2000/svg}"
    assert picture.find(f"{svg}title").text
    assert picture.find(f"{svg}desc").text
    groups = picture.findall(f"{svg}g")
    assert 1 <= len(groups) <= 12
    for group in groups:
        place = int(group.get("id").removeprefix("picture-")) - 1437
        answers = [one[place] for one in result["network"]["answers"]]
        wrong = [one for one in answers if one != result["digits"][place]]
        assert len(group.findall(f"{svg}rect")) == 64 + 1
        said, times = (one.text for one in group.findall(f"{svg}text"))
        really, read = re.fullmatch(r"really (\d), read as (\d)", said).groups()
        assert really == result["digits"][place]
        assert read in wrong
        assert times == f"{len(wrong)} of 10"
    [alt] = re.findall(r'<img src="wrong\.svg"[^>]* alt="([^"]+)"', readme())
    assert f"{len(groups)} " in alt


def test_a_drawing_from_the_saved_result_needs_no_training(
    program, quick, result, tmp_path
):
    program.save(result, tmp_path / "result.json")
    text = program.show(tmp_path / "result.json", tmp_path / "again.svg")
    saved = (NETWORK / "result.json").read_bytes()
    assert (tmp_path / "result.json").read_bytes() == saved
    drawn = (NETWORK / "wrong.svg").read_bytes()
    assert (tmp_path / "again.svg").read_bytes() == drawn
    assert "So the network is " in text


def test_the_packages_are_fixed_and_not_those_of_the_factory():
    lines = (NETWORK / "requirements.txt").read_text(encoding="utf-8").splitlines()
    packages = [line for line in lines if line and not line.startswith("#")]
    assert packages
    for line in packages:
        assert re.fullmatch(r"[a-z0-9-]+==[0-9.]+", line)  # So also no other index.
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert tomllib.loads(text)["project"]["dependencies"] == []
    assert "numpy" not in text
    assert "scikit" not in text


def test_the_readme_says_what_was_not_tried():
    text = flat(readme())
    assert (
        "No graphics card, no Mac, no Windows and no photo of a real page was tried"
        in text
    )
    assert "These 360 pictures were looked at before" in text
    assert "## What a neural network does here" in readme()


def test_every_file_of_the_readme_exists():
    table = readme().split("\n## The files\n")[1]
    names = re.findall(r"^\| `([^`]+)` \|", table, re.M)
    there = {one.name for one in NETWORK.iterdir() if one.is_file()}
    assert set(names) == there - {"README.md"}
    for command in (
        "pip install -r examples/digit-network/requirements.txt",
        "python examples/digit-network/train.py",
        "python examples/digit-network/train.py --final",
        "python examples/digit-network/scoring.py",
    ):
        assert command in readme().splitlines()


def test_the_example_is_linked():
    main = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "(examples/digit-network/README.md)" in main
    guide = (ROOT / "docs" / "using-it.md").read_text(encoding="utf-8")
    assert "(../examples/digit-network)" in guide
