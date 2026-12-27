"""Checks the example in examples/command-systems without packages or the internet."""

import ast
import hashlib
import http.client
import importlib.util
import io
import json
import re
import subprocess
import sys
import tomllib
import urllib.error
import zipfile
from collections import Counter
from pathlib import Path
from unittest.mock import MagicMock

import pytest

ROOT = Path(__file__).parents[1]
HERE = ROOT / "examples" / "command-systems"
PACKAGES = ("sklearn", "numpy", "scipy", "joblib", "threadpoolctl")
MODULES = ("feature_extraction.text", "linear_model", "pipeline")
GROUPS = ("common", "linux", "osx", "windows")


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


@pytest.fixture(scope="module")
def table(rules):
    return rules.read_table()


@pytest.fixture(scope="module")
def parts(rules, table):
    return rules.split(table)


# Collecting, with a small made-up file and a fake download

LICENSE = """**This work is licensed under the
[Creative Commons Attribution 4.0 International
License](https://creativecommons.org/licenses/by/4.0/) (CC-BY).**
"""
PAGES = {
    "pages.en/common/tar.md": "# tar\n\n> Pack files. Often used with `gzip`.\n"
    "> A second line.\n\n- Pack:\n\n`tar cf {{a.tar}}`\n",
    "pages.en/linux/scan.md": "# scan\n\n> Scan names, e.g. `a.org` or i.e. B.\n",
    "pages.en/osx/say.md": '# say\n\n> Speak a "text." See also: `other`.\n',
    "pages.en/osx/gtar.md": "# gtar\n\n> This command is an alias of GNU `tar`.\n",
    "pages.en/windows/ni.md": "# ni\n\n> In PowerShell, this command is an alias of "
    "`New-Item`.\n",
    "pages.en/windows/dir.md": "# dir\n\n> List files.\n",
    "pages.en/android/am.md": "# am\n\n> A fifth system.\n",
    "pages.de/common/tar.md": "# tar\n\n> Dateien packen.\n",
    "pages/common/tar.md": "# tar\n\n> The same page again.\n",
}


def packed(pages=PAGES, license=LICENSE):
    file = io.BytesIO()
    with zipfile.ZipFile(file, "w") as found:
        for name, text in pages.items():
            found.writestr(name, text)
        if license is not None:
            found.writestr("LICENSE.md", license)
    return file.getvalue()


@pytest.fixture
def collector(monkeypatch, tmp_path):
    """collect.py in an empty folder. `answer` is what the fake internet sends."""
    collect = load(monkeypatch, "collect")
    monkeypatch.setattr(collect, "SAVED", tmp_path / "data" / "tldr.zip")
    monkeypatch.setattr(collect, "TABLE", tmp_path / "commands.csv")
    collect.requests = []

    def expect(data):
        monkeypatch.setattr(collect, "SIZE", len(data))
        monkeypatch.setattr(collect, "SHA256", hashlib.sha256(data).hexdigest())
        collect.answer = data

    def urlopen(request, timeout):
        assert timeout
        collect.requests.append(request)
        if isinstance(collect.answer, Exception):
            raise collect.answer
        return io.BytesIO(collect.answer)

    monkeypatch.setattr(collect.urllib.request, "urlopen", urlopen)
    collect.expect = expect
    expect(packed())
    return collect


def test_the_table_is_made_from_the_right_pages(collector, tmp_path, capsys):
    collector.main([])
    assert (tmp_path / "commands.csv").read_bytes().decode() == (
        "command,sentence,group\n"
        "tar,Pack files.,common\n"
        'scan,"Scan names, e.g. `a.org` or i.e. B.",linux\n'
        'say,"Speak a ""text.""",osx\n'
        "dir,List files.,windows\n"
    )
    shown = capsys.readouterr().out
    assert re.search(r"Only an alias +2: 0 common, 0 linux, 1 osx, 1 windows", shown)


def test_the_file_is_fetched_once_and_noted(collector, tmp_path):
    collector.main([])
    first = (tmp_path / "commands.csv").read_bytes()
    collector.main([])
    assert (tmp_path / "commands.csv").read_bytes() == first
    [request] = collector.requests
    assert request.full_url == collector.ADDRESS
    assert collector.SAVED.read_bytes() == collector.answer
    note = json.loads((tmp_path / "data" / "source.json").read_text())
    assert note["address"] == collector.ADDRESS
    assert note["sha256"] == collector.SHA256
    assert re.match(r"\d{4}-\d\d-\d\dT", note["time"])


def bad_answers():
    good = packed()
    busy = {"Retry-After": "120"}
    return {
        "another checksum": good[:-1] + b"x",
        "bytes came instead": good[: len(good) // 2],
        "came instead of": b"<html>Something went wrong</html>",
        "more than the expected": good + b"more",
        "Try again after: 120": urllib.error.HTTPError("", 429, "", busy, None),
        "the answer was 404": urllib.error.HTTPError("", 404, "", {}, None),
        "no network": urllib.error.URLError("no network"),
        "download failed": http.client.IncompleteRead(b""),
        "failed: too slow": TimeoutError("too slow"),
    }


@pytest.mark.parametrize("message", bad_answers())
def test_a_bad_download_stops_and_replaces_nothing(collector, tmp_path, message):
    collector.SAVED.parent.mkdir()
    collector.SAVED.write_bytes(b"old file")
    collector.TABLE.write_bytes(b"old table")
    collector.answer = bad_answers()[message]
    with pytest.raises(SystemExit, match=f"Stopped: .*{message}"):
        collector.main([])
    assert len(collector.requests) == 1
    assert collector.SAVED.read_bytes() == b"old file"
    assert collector.TABLE.read_bytes() == b"old table"
    assert [one.name for one in collector.SAVED.parent.iterdir()] == ["tldr.zip"]


def test_a_download_that_never_ends_is_stopped(collector, monkeypatch):
    monkeypatch.setattr(collector, "LONGEST", -1)
    with pytest.raises(SystemExit, match="took longer"):
        collector.main([])


@pytest.mark.parametrize(
    "license",
    [
        None,
        "The MIT License",
        LICENSE.replace("Attribution", "Attribution-NonCommercial"),
        LICENSE.replace("/by/4.0/", "/by-nc/4.0/"),
    ],
)
def test_without_the_right_license_there_is_no_table(collector, license):
    collector.expect(packed(license=license))
    with pytest.raises(SystemExit, match="LICENSE.md"):
        collector.main([])
    assert not collector.TABLE.exists()


def test_a_page_without_a_description_stops(collector):
    collector.expect(packed({"pages.en/linux/x.md": "# x\n"}))
    with pytest.raises(SystemExit, match="no description"):
        collector.main([])


def test_only_common_rows_are_drawn_and_copies_are_left_out(collector, monkeypatch):
    monkeypatch.setattr(collector, "LIMIT", 10)
    many = [(f"c{number:02}", "Text.", "common") for number in range(30)]
    few = [(f"{group}{n}", "Text.", group) for group in GROUPS[1:] for n in range(2)]
    rows = collector.unique([*few, *many, few[0]])
    assert len(rows) == 36
    chosen = collector.choose(rows)
    assert len(chosen) == 10
    assert chosen[4:] == few
    assert set(chosen[:4]) < set(many)
    assert chosen == collector.choose(rows)


def test_the_release_and_checksum_are_fixed_and_the_big_file_stays_out(monkeypatch):
    collect = load(monkeypatch, "collect")
    assert re.fullmatch(r"[0-9a-f]{64}", collect.SHA256)
    assert collect.ADDRESS == (
        "https://github.com/tldr-pages/tldr/releases/download/v2.2/tldr.zip"
    )
    assert "data/" in (HERE / ".gitignore").read_text().splitlines()
    assert collect.SAVED.parent == HERE / "data"
    asked = ["git", "ls-files", "examples/command-systems"]
    tracked = subprocess.run(
        asked, cwd=ROOT, capture_output=True, text=True, check=True
    )
    assert not [name for name in tracked.stdout.split() if ".zip" in name]


# The saved table


def test_the_table_has_the_promised_rows(table):
    assert 0 < len(table) <= 4000
    assert {group for *_, group in table} == set(GROUPS)
    assert len(set(table)) == len(table)
    for command, sentence, _ in table:
        assert command.strip() and sentence.strip()
        assert "this command is an alias of" not in sentence.lower()


def test_a_table_that_does_not_fit_is_refused(rules, tmp_path):
    path = tmp_path / "commands.csv"
    for text in ("a,b\n", "command,sentence,group\nx,y,android\n", ""):
        path.write_text(text, encoding="utf-8")
        with pytest.raises(rules.CannotScore):
            rules.read_table(path)


# The split


def test_no_family_and_no_sentence_is_in_two_parts(table, parts):
    blocks, test = parts
    assert len(blocks) == 5
    everything = [*blocks, test]
    assert sorted(row for part in everything for row in part) == list(range(len(table)))
    # Worked out in another way than in rules.py.
    families, sentences = {}, {}
    for number, part in enumerate(everything):
        assert {table[row][2] for row in part} == set(GROUPS)
        for row in part:
            command, sentence, _ = table[row]
            first = command.lower().replace("-", " ").replace(".", " ").split(" ")[0]
            same = "".join(one for one in sentence.lower() if one.isalnum())
            families.setdefault(first or command.lower(), set()).add(number)
            sentences.setdefault(same, set()).add(number)
    assert all(len(numbers) == 1 for numbers in families.values())
    assert all(len(numbers) == 1 for numbers in sentences.values())


def test_chains_stay_together(rules):
    rows = [
        ("pacman", "Manage packages.", "linux"),
        ("say", "Speak.", "osx"),
        ("pacman --query", "List packages", "linux"),
        ("other", "LIST  packages!", "common"),
        ("Other.exe", "Something else.", "windows"),
        (".", "Run a file.", "common"),
        ("-x", "Something new.", "common"),
    ]
    assert sorted(rules.chains(rows)) == [[0, 2, 3, 4], [1], [5], [6]]


# The two simple ways


@pytest.mark.parametrize(
    "sentence, group",
    [
        ("Install packages on Debian.", "linux"),
        ("Control `systemd` services.", "linux"),
        ("Change settings of macOS.", "osx"),
        ("Open an Apple disk image.", "osx"),
        ("Run a PowerShell script.", "windows"),
        ("Show the Windows version.", "windows"),
        ("Close a window.", "common"),
        ("Manage multiple windows.", "common"),
        ("Copy files.", "common"),
        ("Copy files between Windows and Linux.", "common"),
    ],
)
def test_the_word_rule(rules, sentence, group):
    assert rules.word_rule(sentence) == group


def test_the_words_of_the_rule_can_be_taken_out(rules):
    assert rules.take_out("A Mac app, for macos and Red Hat.") == "A app, for and ."
    assert rules.take_out("Close a window.") == "Close a window."
    assert rules.names_a_system("From Windows to Linux.")
    assert not rules.names_a_system("Close a window.")


# The scores and how sure they are


def test_the_two_scores(rules):
    real = ["common"] * 6 + ["linux"] * 2
    guesses = ["common"] * 7 + ["linux"]
    assert rules.right(real, guesses) == 7 / 8
    assert rules.average_right(real, guesses) == 0.75
    assert rules.mix_ups(real, guesses)["linux", "common"] == 1


def test_a_range_comes_from_whole_chains(rules):
    real = ["common"] * 50 + ["linux"] * 50
    good, bad = list(real), ["common"] * 50 + ["osx"] * 50
    leads = [("good", "bad"), ("bad", "good"), ("good", "good")]
    guesses = {"good": good, "bad": bad}
    single = rules.ranges(real, guesses, [[row] for row in range(100)], leads)
    assert single["right", "good"] == (1, 1, 1)
    value, low, high = single["right", "bad"]
    # Half of 100 are right, so the usual formula says 0.5 +- 1.96 * 0.05.
    assert value == 0.5
    assert (low, high) == pytest.approx((0.4, 0.6), abs=0.02)
    assert rules.ahead(single, "good", "bad")
    assert not rules.ahead(single, "bad", "good")
    assert not rules.ahead(single, "good", "good")
    # Ten rows each that belong together say less, so the range is wider.
    tens = [list(range(start, start + 10)) for start in range(0, 100, 10)]
    _, low_, high_ = rules.ranges(real, guesses, tens, leads)["right", "bad"]
    assert high_ - low_ > 2 * (high - low)


def test_more_than_names_needs_both_answers(rules):
    def judged(one, other):
        key = "average", rules.MODEL, rules.ALWAYS
        without = "average", rules.WITHOUT, rules.ALWAYS
        return {
            "unnamed": {"ranges": {key: (0.1, one, 0.2)}},
            "all": {"ranges": {without: (0.1, other, 0.2)}},
        }

    assert rules.more_than_names(judged(0.05, 0.05))
    assert not rules.more_than_names(judged(-0.01, 0.05))
    assert not rules.more_than_names(judged(0.05, 0))


# Training, with a fake model


@pytest.fixture
def trainer(rules, monkeypatch, tmp_path):
    """train.py with a model that always says linux. It writes down what it gets."""
    for name in (*PACKAGES, *(f"sklearn.{one}" for one in MODULES)):
        monkeypatch.setitem(sys.modules, name, MagicMock(__version__="0"))
    monkeypatch.setitem(sys.modules, "sklearn.feature_extraction", MagicMock())
    train = load(monkeypatch, "train")
    train.calls = []

    def guess(settings, sentences, groups, others):
        assert len(sentences) == len(groups)
        train.calls.append((settings, sentences, others))
        return ["linux"] * len(others)

    monkeypatch.setattr(train, "guess", guess)
    monkeypatch.setattr(train, "strongest_words", lambda *_: {"linux": ["disk"]})
    monkeypatch.setattr(rules, "RESULT", tmp_path / "result.json")
    monkeypatch.setattr(rules, "DRAWS", 40)
    return train


def test_without_final_the_test_part_is_left_alone(
    trainer, rules, table, parts, tmp_path, capsys
):
    trainer.main([])
    blocks, test = parts
    # No sentence is in two parts, so a sentence shows which part a row is from.
    kept = {table[row][1] for row in test}
    assert len(trainer.calls) == 5 * len(rules.CHOICES)
    for number, (settings, learn, check) in enumerate(trainer.calls):
        assert settings == rules.CHOICES[number // 5]
        assert check == [table[row][1] for row in blocks[number % 5]]
        assert len(learn) + len(check) == len(table) - len(test)
        assert not kept & {*learn, *check}
        assert not set(learn) & set(check)
    assert "The test part wasn't used" in capsys.readouterr().out
    assert not list(tmp_path.iterdir())


def test_with_final_each_model_gets_the_test_part_once(
    trainer, rules, table, parts, tmp_path
):
    trainer.main(["--final"])
    _, test = parts
    kept = [table[row][1] for row in test]
    first, second = trainer.calls[5 * len(rules.CHOICES) :]
    assert first[2] == kept
    assert second[2] == [rules.take_out(sentence) for sentence in kept]
    for _, learn, _ in (first, second):
        assert len(learn) == len(table) - len(test)
    assert not set(kept) & set(first[1])
    assert not any(rules.names_a_system(text) for text in second[1] + second[2])
    saved = json.loads((tmp_path / "result.json").read_text(encoding="utf-8"))
    assert saved["guesses"]["model"] == "l" * len(test)
    # And never a second time.
    before = len(trainer.calls)
    with pytest.raises(SystemExit, match="already done"):
        trainer.main(["--final"])
    assert len(trainer.calls) == before


def test_the_choice_uses_the_average_of_the_groups(rules):
    scores = [
        {"settings": "a", "right": 0.9, "average": 0.4},
        {"settings": "b", "right": 0.7, "average": 0.5},
        {"settings": "c", "right": 0.8, "average": 0.5},
    ]
    assert rules.pick(scores) == "b"


# Without the internet, and with fixed packages


def test_training_makes_no_connection():
    allowed = {*PACKAGES, "rules", "argparse", "platform", "sys", "time", "csv"}
    allowed |= {"hashlib", "json", "random", "re", "collections", "pathlib"}
    allowed |= {"statistics"}
    for name in ("train.py", "rules.py"):
        used = set()
        for part in ast.walk(ast.parse((HERE / name).read_text(encoding="utf-8"))):
            if isinstance(part, ast.Import):
                used |= {one.name.partition(".")[0] for one in part.names}
            elif isinstance(part, ast.ImportFrom):
                used.add(part.module.partition(".")[0])
        assert used <= allowed


def test_the_packages_are_fixed_and_not_those_of_the_factory():
    lines = (HERE / "requirements.txt").read_text(encoding="utf-8").splitlines()
    lines = [line for line in lines if line and not line.startswith("#")]
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert tomllib.loads(text)["project"]["dependencies"] == []
    assert any(line.startswith("scikit-learn==") for line in lines)
    for line in lines:
        assert re.fullmatch(r"[a-z0-9-]+==[0-9.]+", line)  # So also no other index.
        assert line.partition("==")[0] not in text


# The saved result and the README


@pytest.fixture(scope="module")
def result():
    return json.loads((HERE / "result.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def judged(rules, table, result):
    return rules.judge(table, result["guesses"])


@pytest.fixture(scope="module")
def readme():
    return (HERE / "README.md").read_text(encoding="utf-8")


def flat(text):
    return " ".join(text.split())


def cells(readme, start):
    """The rows of the table whose first line begins with `start`."""
    lines = readme.split(f"\n| {start} |")[1].split("\n\n")[0].splitlines()[2:]
    return [[one.strip(" *") for one in line.split("|")[1:-1]] for line in lines]


def points(value):
    return f"{100 * value:.1f}"


def test_the_saved_result_belongs_to_the_table(rules, table, result, parts):
    assert result["table"] == rules.table_checksum()
    assert list(result["guesses"]) == list(rules.NAMES)
    assert result["seconds"] < 120
    assert [one["settings"] for one in result["choices"]] == rules.CHOICES
    assert result["settings"] == rules.pick(result["choices"])
    sentences = [table[row][1] for row in parts[1]]
    by_rule = [rules.word_rule(sentence) for sentence in sentences]
    assert result["guesses"][rules.RULE] == rules.pack(by_rule)
    assert result["guesses"][rules.ALWAYS] == "c" * len(sentences)
    needed = (HERE / "requirements.txt").read_text(encoding="utf-8")
    for name in ("scikit-learn", "numpy"):
        assert f"{name}=={result['versions'][name]}\n" in needed


def test_the_first_lines_of_the_readme_have_the_answer(rules, judged, readme):
    first = flat(readme.split("\n## ")[0])
    everything, unnamed = judged["all"], judged["unnamed"]
    ranges = everything["ranges"]
    counts = rules.mix_ups(everything["real"], everything["guesses"][rules.MODEL])
    many = Counter(everything["real"])
    share, low, high = ranges["right", rules.MODEL]
    hits = sum(counts[group, group] for group in GROUPS)
    assert f"right for {hits} of {sum(many.values())} commands, or {share:.1%}" in first
    assert f"between {low:.1%} and {high:.1%}" in first
    always, rule = (ranges["right", one][0] for one in (rules.ALWAYS, rules.RULE))
    assert f'always saying "all systems" is right for {always:.1%}' in first
    assert f"name of a system is right for {rule:.1%}" in first
    lead, low, high = map(points, ranges["right", rules.MODEL, rules.RULE])
    assert f"is {lead} points" in first
    assert f"its range is {low} to {high}" in first
    # Another result needs other words there, and here.
    assert rules.ahead(ranges, rules.MODEL, rules.RULE)
    mixed = [pair for pair, _ in counts.most_common() if pair[0] != pair[1]]
    assert mixed[:2] == [("linux", "common"), ("common", "linux")]
    assert f"{counts[mixed[0]]} of {many['linux']} Linux commands were taken" in first
    assert f"{counts[mixed[1]]} the other way round" in first
    assert f"{counts['osx', 'osx']} of {many['osx']} Mac commands" in first
    assert f"{counts['windows', 'windows']} of {many['windows']} Windows" in first
    assert rules.more_than_names(judged)
    assert "find the name of a system? Yes" in first
    assert f"Of the {len(unnamed['real'])} sentences that name no system" in first
    model, always = (
        unnamed["ranges"]["right", one][0] for one in (rules.MODEL, rules.ALWAYS)
    )
    assert (
        f'right for {model:.1%}, and always saying "all systems" for {always:.1%}'
        in (first)
    )


def test_the_tables_of_the_readme_have_the_saved_scores(rules, judged, result, readme):
    ranges = judged["all"]["ranges"]
    expected = []
    for name in rules.NAMES:
        row = [name.capitalize()]
        for kind in rules.SCORES:
            value, low, high = ranges[kind, name]
            row += [f"{value:.1%}", f"{low:.1%} to {high:.1%}"]
        expected.append(row)
    assert cells(readme, "On the 800 test rows") == expected

    versions = [
        [
            f"C {one['settings']['C']}"
            + (", equal weight" if one["settings"]["class_weight"] else ""),
            f"{one['right']:.1%}",
            f"{one['average']:.1%}",
        ]
        for one in result["choices"]
    ]
    assert cells(readme, "Version") == versions
    best = versions[rules.CHOICES.index(result["settings"])][0]
    assert f"| **{best}** |" in readme

    real, guesses = judged["all"]["real"], judged["all"]["guesses"]
    counts = rules.mix_ups(real, guesses[rules.MODEL])
    assert cells(readme, "Really") == [
        [
            f"`{group}`",
            *(str(counts[group, other]) for other in GROUPS),
            f"{counts[group, group]} of {real.count(group)}",
        ]
        for group in GROUPS
    ]
    counts = rules.mix_ups(real, guesses[rules.RULE])
    assert (
        f"found {counts['linux', 'linux']} of the {real.count('linux')} Linux "
        f"commands, "
        f"{counts['osx', 'osx']} of the {real.count('osx')} for a Mac and "
        f"{counts['windows', 'windows']} of the {real.count('windows')} for Windows"
    ) in flat(readme)
    assert cells(readme, "Group") == [
        [f"`{group}`", ", ".join(result["words"][group][:6])] for group in GROUPS
    ]


def test_the_counts_in_the_readme_are_those_of_the_table(rules, table, parts, readme):
    text = flat(readme)
    groups = Counter(group for *_, group in table)
    last = cells(readme, "Step")[-1]
    numbers = [len(table), *(groups[group] for group in GROUPS)]
    assert last == ["In the table", *(f"{number:,}" for number in numbers)]
    assert f"**{len(parts[1])} rows were kept aside**" in text
    assert f"learned from the other {len(table) - len(parts[1]):,}" in text
    words = sum(map(len, rules.SYSTEM_WORDS.values()))
    assert f"looks for {words} names" in text
    several = []
    for key in (lambda row: row[0], lambda row: rules.plain(row[1])):
        found = {}
        for row in table:
            found.setdefault(key(row), set()).add(row[2])
        several.append(sum(len(one) > 1 for one in found.values()))
    commands, sentences = several
    assert f"{commands} commands stand in several groups, and so do {sentences}" in text


def test_the_readme_names_the_source_and_the_changes(monkeypatch, readme):
    collect = load(monkeypatch, "collect")
    text = flat(readme.split("\n## The data\n")[1].split("\n## ")[0])
    project = collect.ADDRESS.split("/releases/")[0]
    assert f"[tldr pages]({project})" in text
    assert f"({project}/releases/tag/{collect.RELEASE})" in text
    assert f"release {collect.RELEASE}" in text
    assert "March 7, 2025" in text
    assert f"(https://{collect.LICENSE_LINK})" in text
    assert "CC BY 4.0" in text
    assert "not under the [license of this repo]" in text
    assert "**Changed here:** only the first sentence" in text


def test_the_saved_result_can_be_shown_again(
    rules, table, result, judged, monkeypatch, capsys
):
    monkeypatch.setattr(rules, "judge", lambda *_: judged)
    monkeypatch.setattr(rules, "read_table", lambda: table)
    rules.main()
    text = capsys.readouterr().out
    assert "Better than the word rule in both scores: True" in text
    assert "More than the name of a system: True" in text


def test_the_commands_and_files_of_the_readme_exist(
    trainer, collector, monkeypatch, readme
):
    commands = [line for line in readme.splitlines() if line.startswith("python ex")]
    asked = [line.removeprefix("python examples/command-systems/") for line in commands]
    assert asked == ["train.py", "train.py --final", "rules.py", "collect.py"]
    assert not trainer.make_parser().parse_args([]).final
    assert trainer.make_parser().parse_args(["--final"]).final
    collector.make_parser().parse_args([])
    listed = {row[0].strip("`") for row in cells(readme, "File")}
    there = {one.name for one in HERE.iterdir() if one.is_file()}
    assert listed == there - {"README.md"}


def test_the_example_is_linked():
    main = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "(examples/command-systems/README.md)" in main
    guide = (ROOT / "docs" / "using-it.md").read_text(encoding="utf-8")
    assert "(../examples/command-systems)" in guide
