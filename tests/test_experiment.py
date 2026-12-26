import json
import os
import signal
import subprocess
import sys
import time

import pytest
from conftest import commit, git

from software_factory import training
from software_factory.cli import main

PLAN = f"""
goal = "Guess the height"
score = "accuracy"
better = "higher"
hours = 1
train = "{sys.executable} train.py"
test = "{sys.executable} test.py"
data = ["data"]
test_data = ["kept/test.csv"]

[space]
model = ["line", "tree", "forest"]
depth = {{ from = 1, to = 9 }}
"""

TRIES = """
[[try]]
name = "simple"
why = "The simplest model, to compare with"
settings = { model = "line" }

[[try]]
name = "trees"
why = "They find steps"
settings = { model = "tree", depth = [1, 2, 3, 4] }
"""

TRAIN = """
import json, os
from pathlib import Path
chosen = json.loads(Path(os.environ["FACTORY_SETTINGS"]).read_text())
settings, seed = chosen["settings"], chosen["seed"]
depth = settings.get("depth", 0)
print("secret-in-the-output")
if depth == 4:
    raise SystemExit(3)
Path(os.environ["FACTORY_MODEL"], "model.txt").write_text("x" * (depth + 1))
Path(os.environ["FACTORY_RESULT"]).write_text(json.dumps({
    "score": 0.5 + depth / 10 + seed / 100,
    "details": {"answers per second": 100},
    "mistakes": ["short | people"],
}))
"""

TEST = """
import json, os
from pathlib import Path
size = len(Path(os.environ["FACTORY_MODEL"], "model.txt").read_text())
Path(os.environ["FACTORY_RESULT"]).write_text(json.dumps({"score": size / 10}))
"""


@pytest.fixture
def project(repo):
    commit(repo, "train.py", TRAIN)
    commit(repo, "test.py", TEST)
    commit(repo, "data/one.csv", "1,2\n")
    commit(repo, "kept/test.csv", "3,4\n")
    commit(repo, "height/plan.toml", PLAN)
    commit(repo, "height/tries.toml", TRIES)
    return repo


def change(project, name, old, new):
    text = (project / name).read_text()
    assert old in text
    commit(project, name, text.replace(old, new))


def factory(project, part, *args):
    return main(["experiment", part, str(project / "height"), *args])


def results(project):
    lines = (project / "height/results.jsonl").read_text().splitlines()
    return [json.loads(line) for line in lines]


def test_the_plan_says_what_will_be_tried_and_what_is_left_out(project, capsys):
    change(project, "height/plan.toml", "hours = 1", "hours = 1\nrepeats = 2")
    assert factory(project, "plan") == 0
    out = capsys.readouterr().out
    assert "To try: 5 choices of settings, 2 times each, so 10 trainings" in out
    assert "at most 1 hours" in out
    assert "depth 3, model tree" in out
    assert "model: forest" in out
    assert "depth: anything from 1 to 9 except 1, 2, 3, 4" in out


@pytest.mark.parametrize(
    ("old", "new", "problem"),
    [
        ("hours = 1", "hours = 0", "hours must be a number above 0"),
        ("hours = 1", "", "hours must be a number above 0"),
        ("hours = 1", f"hours = 1{'0' * 400}", "hours must be a number above 0"),
        ("hours = 1", "hours = true", "hours must be a number above 0"),
        ("hours = 1", "hours = 1\nrepeats = 0", "repeats must be"),
        ("hours = 1", "hours = 1\nminutes_per_training = -1", "minutes_per_training"),
        ("hours = 1", "hours = 1\nhuors = 1", "unknown: huors"),
        ('better = "higher"', 'better = "more"', "better must be"),
        ('goal = "Guess the height"', "goal = 1", "goal must be text"),
        ('data = ["data"]', "data = []", "data must be a list"),
        ('["kept/test.csv"]', '["data/one.csv"]', "isn't kept aside"),
        ('["kept/test.csv"]', '["."]', "isn't kept aside"),
        ('["kept/test.csv"]', '["kept/../data"]', "isn't kept aside"),
        ('["kept/test.csv"]', '["link/one.csv"]', "isn't kept aside"),
        ("from = 1, to = 9", "from = 9, to = 1", "space.depth must be"),
        ('["line", "tree", "forest"]', "[]", "space.model must be"),
        ("goal =", "goal", "can't read"),
    ],
)
def test_a_wrong_plan_is_refused(project, capsys, old, new, problem):
    (project / "link").symlink_to(project / "data")
    change(project, "height/plan.toml", old, new)
    assert factory(project, "plan") == 1
    assert problem in capsys.readouterr().err


@pytest.mark.parametrize(
    ("old", "new", "problem"),
    [
        ('"line"', '"net"', "model can't be net. The plan allows line, tree, forest"),
        ("[1, 2, 3, 4]", "[1, 10]", "depth can't be 10. The plan allows 1 to 9"),
        ("[1, 2, 3, 4]", "true", "depth can't be True"),
        ("[1, 2, 3, 4]", "[]", "depth has no values"),
        ("depth =", "speed =", "speed is not in the plan"),
        ('name = "trees"', "", "must have name, why and settings"),
        ('name = "trees"', 'name = ""', "name must be one line"),
        ("[[try]]", "[[tries]]", "must be a list of [[try]]"),
    ],
)
def test_a_try_must_stay_inside_the_plan(project, capsys, old, new, problem):
    change(project, "height/tries.toml", old, new)
    assert factory(project, "run") == 1
    assert problem in capsys.readouterr().err
    assert not (project / "height/results.jsonl").exists()


def test_far_too_many_tries_are_refused_at_once(project, capsys):
    many = "[" + ", ".join(f"1.{number}" for number in range(100, 1000)) + "]"
    change(
        project,
        "height/plan.toml",
        "[space]",
        "[space]\na = { from = 1, to = 9 }\nb = { from = 1, to = 9 }",
    )
    change(project, "height/tries.toml", "depth =", f"a = {many}, b = {many}, depth =")
    assert factory(project, "plan") == 1
    assert "more than 10,000" in capsys.readouterr().err


def test_the_same_settings_are_tried_once(project, capsys):
    text = (project / "height/tries.toml").read_text()
    commit(project, "height/tries.toml", text + text)
    assert factory(project, "plan") == 0
    assert "To try: 5 choices" in capsys.readouterr().out


def test_every_training_is_recorded_also_a_failed_one(project, capsys):
    assert factory(project, "run") == 0
    assert "Everything on the list is done" in capsys.readouterr().out
    found = results(project)
    assert [one["status"] for one in found] == ["done"] * 4 + ["failed"]
    first, failed = found[0], found[-1]
    assert first["settings"] == {"model": "line"}
    assert (first["score"], first["size"], first["seed"]) == (0.5, 1, 0)
    assert first["seconds"] > 0
    assert first["details"] == {"answers per second": 100}
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=project)
    assert first["commit"] == head.decode().strip()
    assert "ended with 3" in failed["why"]
    # What a program prints could hold a password, so only the computer keeps it.
    assert "secret" not in (project / "height/results.jsonl").read_text()
    log = project / "height" / failed["why"].split("see ")[1]
    assert "secret-in-the-output" in log.read_text()
    status = subprocess.check_output(["git", "status", "--porcelain"], cwd=project)
    assert status.decode().split() == ["??", "height/results.jsonl"]


def test_a_second_run_does_only_what_is_missing(project):
    assert factory(project, "run") == 0
    change(project, "height/tries.toml", "[1, 2, 3, 4]", "[1, 2, 3, 4, 5]")
    assert factory(project, "run") == 0
    assert [one["settings"].get("depth") for one in results(project)] == [
        *(None, 1, 2, 3, 4),
        5,
    ]


def test_failed_trainings_are_done_again_only_when_asked(project):
    assert factory(project, "run") == 0
    change(project, "train.py", "depth == 4", "depth == 40")
    assert factory(project, "run") == 0
    assert len(results(project)) == 5
    assert factory(project, "run", "--again") == 0
    assert [one["status"] for one in results(project)][4:] == ["failed", "done"]


@pytest.mark.parametrize(
    ("written", "why"),
    [
        ("float('nan')", "the score is not a number"),
        ("True", "the score is not a number"),
        ("10 ** 400", "the score is not a number"),
        ("'high'", "the score is not a number"),
        ("1, 'details': {'a': 'b'}", "the details are not numbers"),
        ("1, 'mistakes': 'many'", "the mistakes are not a list"),
    ],
)
def test_a_result_that_makes_no_sense_counts_as_failed(project, written, why):
    change(project, "train.py", "0.5 + depth / 10 + seed / 100", written)
    text = (project / "train.py").read_text()
    if "," in written:  # The later value would win.
        name = written.split("'")[1]
        kept = [line for line in text.splitlines() if f'    "{name}"' not in line]
        commit(project, "train.py", "\n".join(kept))
    assert factory(project, "run") == 0
    assert why in results(project)[0]["why"]
    assert not (project / "height/models" / f"{results(project)[0]['id']}-0").exists()


def test_a_training_that_writes_nothing_counts_as_failed(project):
    commit(project, "train.py", "")
    assert factory(project, "run") == 0
    assert results(project)[0]["why"] == "it wrote no result that can be read"


def test_the_hours_of_the_plan_are_kept_and_the_rest_waits(project, capsys):
    commit(project, "train.py", TRAIN + "\nimport time; time.sleep(60)\n")
    change(project, "height/plan.toml", "hours = 1", "hours = 0.0002")
    start = time.monotonic()
    assert factory(project, "run") == 0
    assert time.monotonic() - start < 30
    assert "hours of the plan are used. Not done: 4 trainings" in (
        capsys.readouterr().out
    )
    (only,) = results(project)
    assert only["status"] == "stopped"
    # With more hours, what was cut off is done again.
    commit(project, "train.py", TRAIN)
    change(project, "height/plan.toml", "hours = 0.0002", "hours = 1")
    assert factory(project, "run") == 0
    assert results(project)[1]["id"] == only["id"]
    assert results(project)[1]["status"] == "done"


def test_one_slow_training_fails_and_the_others_go_on(project):
    slow = "\nimport time\nif depth == 1: time.sleep(60)\n"
    commit(project, "train.py", TRAIN + slow)
    minutes = "hours = 1\nminutes_per_training = 0.02"
    change(project, "height/plan.toml", "hours = 1", minutes)
    assert factory(project, "run") == 0
    found = results(project)
    assert [one["status"] for one in found[:3]] == ["done", "failed", "done"]
    assert found[1]["why"] == "took longer than 0.02 minutes"


@pytest.mark.skipif(os.name == "nt", reason="Windows has no process groups")
def test_nothing_goes_on_working_after_a_training_was_stopped(project):
    child = "import time, pathlib; time.sleep(4); pathlib.Path('late').touch()"
    start = (
        f"import subprocess, sys; subprocess.Popen([sys.executable, '-c', {child!r}])"
    )
    commit(project, "train.py", f"{start}\nimport time; time.sleep(60)")
    change(project, "height/plan.toml", "hours = 1", "hours = 0.0005")
    assert factory(project, "run") == 0
    time.sleep(4)
    assert not (project / "late").exists()


def test_code_that_is_not_committed_is_refused(project, capsys):
    (project / "train.py").write_text(TRAIN + "# new\n")
    assert factory(project, "run") == 1
    assert "commit this first" in capsys.readouterr().err
    git(project, "checkout", "train.py")
    (project / "helper.py").write_text("")
    assert factory(project, "run") == 1
    assert "helper.py" in capsys.readouterr().err


def test_a_training_may_leave_new_files_behind(project):
    commit(project, "train.py", TRAIN + "\nPath('cache').touch()\n")
    assert factory(project, "run") == 0
    assert len(results(project)) == 5


def test_data_does_not_have_to_be_in_git(project):
    git(project, "rm", "-r", "--cached", "data")
    git(project, "commit", "-m", "Data is too big")
    assert factory(project, "run") == 0


def test_missing_data_is_refused(project, capsys):
    git(project, "rm", "-r", "data")
    git(project, "commit", "-m", "Gone")
    assert factory(project, "run") == 1
    assert "the data data is not here" in capsys.readouterr().err


def test_data_that_changes_during_a_run_stops_it(project, capsys):
    grow = "\nopen('data/one.csv', 'a').write('5,6')\n"
    commit(project, "train.py", TRAIN + grow)
    assert factory(project, "run") == 1
    assert "the data changed during the run" in capsys.readouterr().err
    assert len(results(project)) == 1


@pytest.mark.parametrize("name", ["data/one.csv", "kept/test.csv"])
def test_new_data_needs_new_trainings(project, name):
    assert factory(project, "run") == 0
    commit(project, name, "7,8\n")
    assert factory(project, "compare") == 1
    assert factory(project, "run") == 0
    assert len(results(project)) == 10


def test_only_the_best_models_stay_on_the_disk(project):
    change(project, "height/tries.toml", "[1, 2, 3, 4]", "[3, 2, 1, 4, 5]")
    assert factory(project, "run") == 0
    left = {path.parent.name for path in project.glob("height/models/*/model.txt")}
    best = {
        f"{one['id']}-0"
        for one in results(project)
        if one["settings"].get("depth") in (2, 3, 5)
    }
    assert left == best


def test_two_runs_at_once_are_refused(project, capsys):
    pytest.importorskip("fcntl")
    with training._only_one(project / "height"):
        assert factory(project, "run") == 1
    assert "running already" in capsys.readouterr().err


def test_the_best_models_are_tested_once_on_the_kept_aside_data(project, capsys):
    assert factory(project, "run") == 0
    assert factory(project, "final") == 0
    tests = [one for one in results(project) if one["kind"] == "test"]
    assert [one["settings"]["depth"] for one in tests] == [3, 2, 1] * 2
    assert [one["score"] for one in tests] == [None] * 3 + [0.4, 0.3, 0.2]
    assert factory(project, "final") == 0
    assert len(results(project)) == 11
    capsys.readouterr()
    assert factory(project, "run") == 1
    assert "no longer be fair" in capsys.readouterr().err


def test_a_broken_test_can_be_fixed_and_done_again(project):
    assert factory(project, "run") == 0
    commit(project, "test.py", "raise SystemExit(1)")
    assert factory(project, "final") == 0
    commit(project, "test.py", TEST)
    assert factory(project, "final") == 0
    statuses = [one["status"] for one in results(project) if one["kind"] == "test"]
    assert statuses == ["started"] * 3 + ["failed"] * 3 + ["done"] * 3


def test_the_final_test_waits_until_the_list_is_done(project, capsys):
    assert factory(project, "final") == 1
    assert "5 trainings are not done yet" in capsys.readouterr().err


def test_the_final_test_needs_the_models(project, capsys):
    assert factory(project, "run") == 0
    for path in project.glob("height/models/*-0"):
        for file in path.iterdir():
            file.unlink()
        path.rmdir()
    assert factory(project, "final") == 1
    assert "not on this computer" in capsys.readouterr().err


def compare(project, capsys):
    capsys.readouterr()
    assert factory(project, "compare") == 0
    return capsys.readouterr().out


def test_the_comparison_shows_the_best_first_and_picks_no_winner(project, capsys):
    assert factory(project, "run") == 0
    page = compare(project, capsys)
    rows = [line for line in page.splitlines() if line.startswith("| ")]
    assert "depth 3, model tree | 0.8 | not tested" in rows[2]
    assert "simple" in rows[5]
    assert "You pick the winner" in page
    assert "Not final yet" in page
    assert "Each model was trained once" in page
    assert "short \\| people" in page
    assert "4 of 5 choices of settings" in page
    assert "ended with 3" in page
    assert "model: forest" in page
    assert "depth: anything from 1 to 9 except 1, 2, 3, 4" in page
    assert factory(project, "final") == 0
    page = compare(project, capsys)
    assert "depth 3, model tree | 0.8 | 0.4 |" in page
    assert "Not final yet" not in page


def test_lower_can_be_better(project, capsys):
    change(project, "height/plan.toml", '"higher"', '"lower"')
    assert factory(project, "run") == 0
    rows = [
        line for line in compare(project, capsys).splitlines() if line.startswith("| 1")
    ]
    assert "simple" in rows[0]


def test_repeats_show_if_a_lead_can_be_luck(project, capsys):
    change(project, "height/plan.toml", "hours = 1", "hours = 1\nrepeats = 3")
    assert factory(project, "run") == 0
    page = compare(project, capsys)
    assert "0.81 (0.8 to 0.82)" in page
    assert "better than all others in each of its 3 trainings" in page
    assert "Too close" not in page


def test_models_that_overlap_are_too_close_to_call(project, capsys):
    change(project, "height/plan.toml", "hours = 1", "hours = 1\nrepeats = 2")
    change(project, "train.py", "seed / 100", "seed / 8")
    assert factory(project, "run") == 0
    page = compare(project, capsys)
    second = [one for one in results(project) if one["settings"].get("depth") == 2]
    third = [one for one in results(project) if one["settings"].get("depth") == 1]
    close = next(line for line in page.splitlines() if "Too close to call" in line)
    assert second[0]["id"] in close
    assert third[0]["id"] not in close


def test_changed_code_is_mentioned_but_a_longer_list_is_not(project, capsys):
    assert factory(project, "run") == 0
    change(project, "height/tries.toml", "[1, 2, 3, 4]", "[1, 2, 3, 4, 5]")
    assert factory(project, "run") == 0
    assert "code changed between trainings" not in compare(project, capsys)
    change(project, "height/tries.toml", "4, 5]", "4, 5, 6]")
    commit(project, "train.py", TRAIN + "# better\n")
    assert factory(project, "run") == 0
    assert "code changed between trainings" in compare(project, capsys)


def test_a_broken_line_in_the_results_is_named(project, capsys):
    assert factory(project, "run") == 0
    path = project / "height/results.jsonl"
    text = path.read_text()
    broken = [
        '{"kind": "train"}',
        text.splitlines()[0].replace('"answers per second": 100', '"a": "b"'),
        text.splitlines()[0].replace('"short | people"', "5"),
        text.splitlines()[0].replace('"line"', "[1]"),
    ]
    for line in broken:
        path.write_text(f"{text}{line}\n")
        assert factory(project, "compare") == 1
        assert "line 6 is not a result" in capsys.readouterr().err


def test_a_missing_folder_is_named(project, capsys):
    assert main(["experiment", "run", str(project / "nothing")]) == 1
    assert "nothing" in capsys.readouterr().err


def test_ctrl_c_keeps_what_is_done_and_the_next_run_goes_on(
    project, capsys, monkeypatch
):
    real = training._shell
    monkeypatch.setattr(training, "_shell", _interrupted_at(3, real))
    assert factory(project, "run") == 1
    assert "Use the same command to go on" in capsys.readouterr().err
    assert len(results(project)) == 2
    monkeypatch.setattr(training, "_shell", real)
    assert factory(project, "run") == 0
    assert len(results(project)) == 5


def _interrupted_at(number, real):
    calls = []

    def shell(*args):
        calls.append(args)
        if len(calls) == number:
            raise KeyboardInterrupt
        return real(*args)

    return shell


@pytest.mark.skipif(os.name == "nt", reason="Windows has no such signals")
@pytest.mark.parametrize("sign", ["SIGTERM", "SIGHUP", "SIGINT"])
def test_ending_the_program_also_ends_the_training(project, sign):
    late = "\nimport time; Path('begun').touch(); time.sleep(3); Path('late').touch()\n"
    commit(project, "train.py", TRAIN + late)
    run = "import sys; from software_factory.cli import main; sys.exit(main())"
    process = subprocess.Popen(
        [sys.executable, "-c", run, "experiment", "run", str(project / "height")],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    limit = time.monotonic() + 30
    while not (project / "begun").exists() and time.monotonic() < limit:
        time.sleep(0.05)
    process.send_signal(getattr(signal, sign))
    _, err = process.communicate(timeout=30)
    assert process.returncode == 1
    assert err.decode().strip() == "error: stopped. Use the same command to go on"
    time.sleep(3.5)
    assert not (project / "late").exists()


def test_new_training_data_does_not_free_the_kept_aside_data(project, capsys):
    assert factory(project, "run") == 0
    assert factory(project, "final") == 0
    count = len(results(project))
    commit(project, "data/one.csv", "7,8\n")
    assert factory(project, "run") == 1
    assert "used already" in capsys.readouterr().err
    assert factory(project, "final") == 1
    assert "used already" in capsys.readouterr().err
    assert len(results(project)) == count
    commit(project, "kept/test.csv", "9,9\n")
    assert factory(project, "run") == 0


def test_files_that_the_computer_adds_are_not_data(project):
    assert factory(project, "run") == 0
    (project / "data/.DS_Store").write_text("x")
    assert factory(project, "run") == 0
    assert len(results(project)) == 5


def test_a_final_test_that_was_cut_off_still_counts_and_goes_on(
    project, capsys, monkeypatch
):
    assert factory(project, "run") == 0
    real = training._shell
    monkeypatch.setattr(training, "_shell", _interrupted_at(2, real))
    assert factory(project, "final") == 1
    assert "stopped. Use the same command" in capsys.readouterr().err
    monkeypatch.setattr(training, "_shell", real)
    assert factory(project, "run") == 1
    assert "used already" in capsys.readouterr().err
    # Another list must not bring other models to the test.
    change(project, "height/tries.toml", "[1, 2, 3, 4]", "[1]")
    assert factory(project, "final") == 0
    tests = [one for one in results(project) if one["kind"] == "test"]
    assert [one["score"] for one in tests] == [None] * 3 + [0.4, 0.3, 0.2]


def test_data_behind_a_link_counts_too(project, tmp_path_factory):
    outside = tmp_path_factory.mktemp("outside")
    (outside / "big.csv").write_text("1\n")
    (project / "data/big").symlink_to(outside)
    (outside / "back").symlink_to(project / "data")
    assert factory(project, "run") == 0
    (outside / "big.csv").write_text("2\n")
    assert factory(project, "run") == 0
    assert len(results(project)) == 10


@pytest.mark.parametrize("part", ["run", "final", "compare"])
def test_kept_aside_data_linked_into_the_training_data_is_refused(
    project, capsys, part
):
    (project / "data/more.csv").symlink_to(project / "kept/test.csv")
    assert factory(project, part) == 1
    assert "isn't kept aside" in capsys.readouterr().err
    assert not (project / "height/results.jsonl").exists()


def test_a_link_to_nothing_is_refused(project, capsys):
    (project / "data/gone").symlink_to(project / "nowhere")
    assert factory(project, "run") == 1
    assert "link to nothing" in capsys.readouterr().err


def test_a_result_names_the_commit_that_its_training_started_with(project):
    save = "git commit --allow-empty -m x"
    commit(project, "train.py", f"{TRAIN}\nos.system('{save}')\n")
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=project)
    assert factory(project, "run") == 0
    assert results(project)[0]["commit"] == head.decode().strip()
    assert results(project)[1]["commit"] != head.decode().strip()


def test_deleted_models_that_become_the_best_are_trained_again(project, capsys):
    change(project, "height/tries.toml", "[1, 2, 3, 4]", "[3, 2, 1, 5]")
    assert factory(project, "run") == 0
    # Without the best, one takes its place whose model was deleted.
    change(project, "height/tries.toml", "[3, 2, 1, 5]", "[3, 2, 1]")
    assert factory(project, "final") == 1
    assert "not on this computer" in capsys.readouterr().err
    assert factory(project, "run") == 0
    assert len(results(project)) == 6
    assert factory(project, "final") == 0


def test_strange_files_give_one_line(project, capsys):
    (project / "height/models").write_text("")
    git(project, "add", ".")
    git(project, "commit", "-m", "Odd")
    assert factory(project, "run") == 1
    assert "File exists" in capsys.readouterr().err
    commit(project, "height/tries.toml", "try = " + "[" * 5000 + "]" * 5000)
    assert factory(project, "plan") == 1
    assert "can't read" in capsys.readouterr().err


def test_names_from_the_project_cannot_break_the_table(project, capsys):
    change(project, "train.py", "answers per second", "a|b")
    assert factory(project, "run") == 0
    assert "| a\\|b |" in compare(project, capsys)


def test_a_model_that_was_cut_off_is_never_tested(project, monkeypatch):
    assert factory(project, "run") == 0
    for path in project.glob("height/models/*/model.txt"):
        path.unlink()
        path.parent.rmdir()
    real = training._shell

    def half(command, root, variables, *rest):
        real(command, root, variables, *rest)
        raise KeyboardInterrupt

    monkeypatch.setattr(training, "_shell", half)
    assert factory(project, "run") == 1
    monkeypatch.setattr(training, "_shell", real)
    assert factory(project, "final") == 1
    assert factory(project, "run") == 0
    # The one that was cut off is done again too, not only the other two.
    assert len(results(project)) == 8
    assert factory(project, "final") == 0


def test_a_model_from_other_data_is_never_tested(project, capsys):
    assert factory(project, "run") == 0
    commit(project, "data/one.csv", "7,8\n")
    assert factory(project, "run") == 0
    commit(project, "data/one.csv", "1,2\n")
    capsys.readouterr()
    assert factory(project, "final") == 1
    assert "not on this computer" in capsys.readouterr().err
    assert factory(project, "run") == 0
    assert len(results(project)) == 13
    assert factory(project, "final") == 0


def test_values_of_an_older_plan_do_not_break_the_page(project, capsys):
    old, new = "{ from = 1, to = 9 }", '["deep", 1]'
    change(project, "height/plan.toml", old, new)
    change(project, "height/tries.toml", "[1, 2, 3, 4]", '["deep", 1]')
    commit(project, "train.py", TRAIN.replace('"depth", 0)', '"depth", 0) and 1'))
    assert factory(project, "run") == 0
    change(project, "height/plan.toml", new, old)
    change(project, "height/tries.toml", '["deep", 1]', "[1]")
    assert "depth: anything from 1 to 9 except 1" in compare(project, capsys)


def test_more_repeats_without_hours_say_what_to_do(project, capsys):
    assert factory(project, "run") == 0
    change(project, "height/plan.toml", "hours = 1", "hours = 0.00001\nrepeats = 2")
    assert factory(project, "final") == 1
    assert "more hours or fewer repeats" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("name", "old", "new", "problem"),
    [
        ("plan", "hours = 1", "hours = 1\nrepeats = 2", "done with repeats = 1"),
        ("tries", "[1, 2, 3, 4]", "[1, 2]", "no longer on the list. Put it back"),
    ],
)
def test_a_final_test_cannot_disappear_from_the_page(
    project, capsys, name, old, new, problem
):
    assert factory(project, "run") == 0
    assert factory(project, "final") == 0
    change(project, f"height/{name}.toml", old, new)
    assert factory(project, "compare") == 1
    assert problem in capsys.readouterr().err


def test_an_unfinished_final_test_is_shown_as_such(project, capsys):
    assert factory(project, "run") == 0
    commit(project, "test.py", "raise SystemExit(1)")
    capsys.readouterr()
    assert factory(project, "final") == 0
    assert "3 tests failed. Fix the test command" in capsys.readouterr().out
    assert "0 of 3 models have all their results" in compare(project, capsys)
