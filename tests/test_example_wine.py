"""Checks the example in examples/wine without scikit-learn, so it trains nothing."""

import re
from collections import defaultdict
from dataclasses import replace
from pathlib import Path

from software_factory import comparison, experiment
from software_factory.cli import main

ROOT = Path(__file__).parents[1]
WINE = ROOT / "examples" / "wine"
FOLDER = WINE / "experiment"
LINK = "examples/wine/README.md"
SIMPLE = "average"
MISTAKE = r"(weak|medium|strong) wine guessed too (low|high) \((1 time|\d+ times)\)"


def loaded():
    plan = experiment.load_plan(FOLDER)
    return plan, experiment.load_tries(FOLDER, plan), experiment.load_results(FOLDER)


def trainings():
    plan, tries, results = loaded()
    return experiment.complete(tries, results, results[0].data, plan.repeats)


def readme():
    return (WINE / "README.md").read_text(encoding="utf-8")


def section(title):
    [text] = [one for one in readme().split("\n## ") if one.partition("\n")[0] == title]
    return text.partition("\n")[2].strip()


def test_every_file_is_there():
    names = ("README.md", "requirements.txt", "make_data.py", "train.py", "test.py")
    assert [name for name in names if not (WINE / name).is_file()] == []
    plan, _, _ = loaded()
    # The commands of a plan run in the main folder of the repo.
    for command, name in ((plan.train, "train.py"), (plan.test, "test.py")):
        program, path = command.split()
        assert program == "python"
        assert ROOT / path == WINE / name


def test_the_readme_names_the_source_and_its_license():
    text = section("The data")
    assert "https://archive.ics.uci.edu/dataset/109/wine" in text
    assert "Aeberhard" in text
    assert "scikit-learn" in text
    assert "[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)" in text


def test_nothing_is_downloaded():
    code = (WINE / "make_data.py").read_text(encoding="utf-8")
    assert "load_wine(" in code
    assert not re.search(r"https?:|urllib|requests|fetch_", code)


def test_the_plan_is_accepted_and_lower_is_better(capsys):
    assert main(["experiment", "plan", str(FOLDER)]) == 0
    assert "lower is better" in capsys.readouterr().out
    plan, _, _ = loaded()
    assert plan.higher_is_better is False


def test_at_least_three_kinds_of_models_are_compared():
    _, tries, _ = loaded()
    choices = defaultdict(int)
    for one in tries:
        choices[one.settings["model"]] += 1
    del choices[SIMPLE]
    assert len([kind for kind, count in choices.items() if count >= 2]) >= 3


def test_every_training_was_done_on_the_same_data_and_code():
    plan, tries, results = loaded()
    assert plan.repeats >= 2
    assert trainings().keys() == {one.id for one in tries}
    assert len({one.data for one in results}) == 1
    assert len({one.code for one in results}) == 1


def test_the_page_is_what_the_factory_writes_today():
    """If this fails, write the page again. It needs no training, only the results."""
    plan, tries, results = loaded()
    page = (FOLDER / experiment.PAGE).read_text(encoding="utf-8")
    assert page == comparison.page(plan, tries, results, results[0].data) + "\n"
    assert "Lower is better." in page


def test_a_mark_would_show_the_simple_guess_at_its_real_place():
    """Only in memory, because the final test of this example can't be repeated."""
    plan, tries, results = loaded()
    marked = [replace(one, simple=one.settings["model"] == SIMPLE) for one in tries]
    page = comparison.page(plan, marked, results, results[0].data)
    [row] = [line for line in page.splitlines() if ", the simple guess |" in line]
    assert row.startswith("| 27 | always the average (")
    assert "\n16 more did worse than the first 10 and aren't shown.\n" in page
    [line] = [line for line in page.splitlines() if line.startswith("**Compared")]
    assert "in the first scores, the first model (`0479e2986c`) has 0.4156" in line
    assert "the first model is better by 0." in line
    assert "The final test started without the simple guess" in line


def test_the_simple_guess_is_clearly_worse_than_the_best_choice():
    plan, _, _ = loaded()
    groups = trainings()
    [simple] = [one for one in groups.values() if one[0].settings["model"] == SIMPLE]
    best = groups[experiment.ranked(plan, groups)[0]]
    assert max(one.score for one in best) < min(one.score for one in simple)


def test_the_readme_shows_the_best_score_of_each_kind():
    plan, _, _ = loaded()
    groups = trainings()
    scores = {}
    for id in experiment.ranked(plan, groups):
        kind = groups[id][0].settings["model"]
        scores.setdefault(kind, f"{experiment.mean(groups[id]):.3f}")
    rows = re.findall(r"^\| .* \| (0\.\d{3}) \|$", section("What came out"), re.M)
    assert rows == list(scores.values())
    assert list(scores)[-1] == SIMPLE


def test_the_kept_aside_data_was_used_once_for_the_best_three():
    plan, _, results = loaded()
    assert plan.test_data
    assert not set(plan.data) & set(plan.test_data)
    kinds = [one.kind for one in results]
    first = kinds.index(experiment.TEST)
    assert experiment.TRAIN not in kinds[first:]
    groups = trainings()
    best = experiment.ranked(plan, groups)[: experiment.FINALISTS]
    expected = sorted((id, seed) for id in best for seed in range(plan.repeats))
    tests = results[first:]
    for status in (experiment.STARTED, experiment.DONE):
        found = sorted((one.id, one.seed) for one in tests if one.status == status)
        assert found == expected
    assert len(tests) == 2 * len(expected)
    assert len({one.kept for one in results}) == 1


def test_the_readme_shows_the_final_scores():
    plan, _, results = loaded()
    groups = trainings()
    for id in experiment.ranked(plan, groups)[: experiment.FINALISTS]:
        tests = [
            one
            for one in results
            if (one.kind, one.id, one.status) == (experiment.TEST, id, experiment.DONE)
        ]
        first, final = experiment.mean(groups[id]), experiment.mean(tests)
        assert re.search(
            rf"^\| `{id}`.* \| {first:.4f} \| {final:.4f} \|$", readme(), re.M
        )


def test_training_does_not_name_the_kept_aside_data():
    assert "test.csv" not in (WINE / "train.py").read_text(encoding="utf-8")
    assert "test.csv" in (WINE / "test.py").read_text(encoding="utf-8")


def test_mistakes_say_which_wines_and_in_which_direction():
    _, _, results = loaded()
    texts = [text for one in results for text in one.mistakes]
    assert texts
    assert [text for text in texts if not re.fullmatch(MISTAKE, text)] == []


def test_a_person_can_repeat_it():
    text = section("Do it yourself")
    folder = "examples/wine/experiment"
    commands = [
        "pip install -r examples/wine/requirements.txt",
        "python examples/wine/make_data.py",
        *(
            f"factory experiment {name} {folder}"
            for name in ("run", "final", "compare")
        ),
    ]
    assert [one for one in commands if one not in text.splitlines()] == []
    assert "How close should a repeat come?" in text
    lines = (WINE / "requirements.txt").read_text(encoding="utf-8").splitlines()
    packages = [line for line in lines if line and not line.startswith("#")]
    assert packages
    assert [one for one in packages if not re.fullmatch(r"[\w-]+==[\d.]+", one)] == []


def test_the_readme_says_what_was_awkward():
    text = section("What was awkward in the tools")
    assert "None of them is fixed yet" not in text
    kinds = ["Fixed", "Fixed for new searches", "Partly fixed", "Still open"]
    points = re.findall(rf"^- \*\*({'|'.join(kinds)}): ", text, re.M)
    assert len(points) == len(re.findall(r"^- ", text, re.M))
    assert [points.count(one) for one in kinds] == [2, 2, 1, 1]
    # The search was done before a simple guess could be marked.
    assert not any(one.simple for one in loaded()[1])


def test_the_page_compares_close_choices_repeat_by_repeat():
    page = (FOLDER / experiment.PAGE).read_text(encoding="utf-8")
    line = "`0479e2986c` was better than `9120082d58` in 3 of 5 repeats"
    assert f"- {line}" in page.splitlines()
    assert "- `0479e2986c` was better than `df90c81ef8` in 4 of 5 repeats\n" in page
    assert '"largest error" are averages over the repeats' in page
    assert "used the same kept-aside data" in page
    guide = (ROOT / "docs" / "experiments.md").read_text(encoding="utf-8")
    assert line in " ".join(guide.split())
    assert "Use the seed in the same way for every choice" in guide


def test_the_example_is_linked():
    assert f"(../{LINK})" in (ROOT / "docs" / "experiments.md").read_text("utf-8")
    status = (ROOT / "docs" / "status.md").read_text("utf-8")
    [part] = [one for one in status.split("\n#") if one.startswith("## 13.")]
    assert f"(../{LINK})" in part
    assert "(experiment/comparison.md)" in readme()
