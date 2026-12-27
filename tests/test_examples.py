"""Checks the table of all examples, and the one in examples/digits.

This works without scikit-learn, so it trains nothing.
"""

import re
import tomllib
from collections import defaultdict
from pathlib import Path

from software_factory import comparison, experiment
from software_factory.cli import main

ROOT = Path(__file__).parents[1]
DIGITS = ROOT / "examples" / "digits"
FOLDER = DIGITS / "experiment"
LINK = "examples/digits/README.md"


def test_every_example_is_in_the_table_and_a_reader_finds_it():
    text = (ROOT / "examples" / "README.md").read_text("utf-8")
    listed = re.findall(r"^\| \[[^]]+\]\(([\w-]+)/README\.md\) \|", text, re.M)
    folders = [one.name for one in (ROOT / "examples").iterdir() if one.is_dir()]
    assert sorted(listed) == sorted(folders)
    assert "(examples/README.md)" in (ROOT / "README.md").read_text("utf-8")
    guide = (ROOT / "docs" / "using-it.md").read_text("utf-8")
    assert "(../examples/README.md)" in guide


def test_the_links_in_the_examples_work():
    for page in (ROOT / "examples").glob("**/*.md"):
        links = re.findall(r"\]\((?!https?:|#)([^)#]+)", page.read_text("utf-8"))
        for link in links:
            assert (page.parent / link).exists(), f"{page}: {link}"


def loaded():
    plan = experiment.load_plan(FOLDER)
    return plan, experiment.load_tries(FOLDER, plan)


def test_the_plan_is_accepted(capsys):
    assert main(["experiment", "plan", str(FOLDER)]) == 0
    assert "Read a handwritten digit" in capsys.readouterr().out


def test_every_file_is_there():
    names = ("README.md", "requirements.txt", "make_data.py", "train.py", "test.py")
    assert [name for name in names if not (DIGITS / name).is_file()] == []
    plan, _ = loaded()
    # The commands of a plan run in the main folder of the repo.
    for command, name in ((plan.train, "train.py"), (plan.test, "test.py")):
        program, path = command.split()
        assert program == "python"
        assert ROOT / path == DIGITS / name


def test_several_kinds_of_models_are_tried_more_than_once_in_half_an_hour():
    plan, tries = loaded()
    choices = defaultdict(int)
    for one in tries:
        choices[one.settings["model"]] += 1
    assert len([kind for kind, count in choices.items() if count >= 3]) >= 3
    assert plan.repeats >= 2
    assert plan.hours <= 0.5


def test_a_part_of_the_data_is_kept_aside():
    plan, _ = loaded()
    assert plan.test_data
    assert not set(plan.data) & set(plan.test_data)


def test_the_whole_search_was_done():
    plan, tries = loaded()
    results = experiment.load_results(FOLDER)
    assert len({one.data for one in results}) == 1
    groups = experiment.complete(tries, results, results[0].data, plan.repeats)
    assert groups.keys() == {one.id for one in tries}
    best = experiment.ranked(plan, groups)[: experiment.FINALISTS]
    tested = {
        (one.id, one.seed): one
        for one in results
        if one.kind == experiment.TEST and one.status == experiment.DONE
    }
    assert tested.keys() == {(id, seed) for id in best for seed in range(plan.repeats)}
    for one in tested.values():
        assert one.mistakes
        for text in one.mistakes:
            assert re.fullmatch(r"\d read as \d \(\d+ times?\)", text)
    page = (FOLDER / experiment.PAGE).read_text(encoding="utf-8")
    assert [id for id in best if f"`{id}`" not in page] == []
    assert "score on kept-aside data is the one to trust" in page


def test_the_page_is_what_the_factory_writes_today():
    """If this fails, write the page again. It needs no training, only the results."""
    plan, tries = loaded()
    results = experiment.load_results(FOLDER)
    page = (FOLDER / experiment.PAGE).read_text(encoding="utf-8")
    assert page == comparison.page(plan, tries, results, results[0].data) + "\n"
    lines = page.splitlines()
    [same] = [line for line in lines if line.startswith("**Probably the same model:**")]
    assert "`053d5f7e3e` and `0e0996b167`" in same
    mistakes = [line.split(", in ")[0] for line in lines if " read as " in line]
    assert mistakes
    assert len(mistakes) == len(set(mistakes))


def test_the_readme_says_which_choices_are_probably_the_same():
    tests = defaultdict(list)
    for one in experiment.load_results(FOLDER):
        if one.kind == experiment.TEST and one.status == experiment.DONE:
            tests[one.id].append((one.seed, one.score, one.mistakes))
    assert tests["053d5f7e3e"] == tests["0e0996b167"] != tests["c6a854af03"]
    text = " ".join((DIGITS / "README.md").read_text("utf-8").split())
    assert "The last two are probably the same model" in text


def test_the_example_is_linked():
    assert f"(../{LINK})" in (ROOT / "docs" / "experiments.md").read_text("utf-8")
    status = (ROOT / "docs" / "status.md").read_text("utf-8")
    [part] = [one for one in status.split("\n#") if one.startswith("## 13.")]
    assert f"(../{LINK})" in part
    assert "(experiment/comparison.md)" in (DIGITS / "README.md").read_text("utf-8")


def test_the_factory_does_not_need_scikit_learn():
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    project = tomllib.loads(text)["project"]
    assert project["dependencies"] == []
    assert "scikit" not in text
