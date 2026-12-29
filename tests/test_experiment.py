import json
import os
import re
import select
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest
from conftest import commit, git, make_repo, once_started

from software_factory import experiment, training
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


@pytest.fixture(autouse=True)
def wait_exactly(monkeypatch):
    """Lets the factory notice at once that a training has ended.

    With a time limit, Python only looks now and then, up to 50 ms late, and there are
    hundreds of trainings here.
    """
    real = subprocess.Popen.wait

    def wait(process, timeout=None):
        if timeout is not None and process.returncode is None:
            ended = os.pidfd_open(process.pid)
            select.select([ended], [], [], timeout)
            os.close(ended)
            timeout = 0
        return real(process, timeout)

    if hasattr(os, "pidfd_open"):  # Only Linux has it.
        monkeypatch.setattr(subprocess.Popen, "wait", wait)


def make_project(repo):
    make_repo(repo)
    commit(repo, "train.py", TRAIN)
    commit(repo, "test.py", TEST)
    commit(repo, "data/one.csv", "1,2\n")
    commit(repo, "kept/test.csv", "3,4\n")
    commit(repo, "height/plan.toml", PLAN)
    commit(repo, "height/tries.toml", TRIES)


def make_trained(repo):
    make_project(repo)
    assert factory(repo, "run") == 0


def make_two_equal(repo):
    make_project(repo)
    equal(repo, 0, 1, 1, 3)


@pytest.fixture
def project(request, copy_of, tmp_path):
    """The project, or what `trained` or `two_equal` says if the test asks for one."""
    starts = {"trained": make_trained, "two_equal": make_two_equal}
    asked = [starts[name] for name in request.fixturenames if name in starts]
    [make] = asked or [make_project]
    return copy_of(make, tmp_path)


@pytest.fixture
def trained(project):
    """Lets the project start as it is after its first run."""


@pytest.fixture
def two_equal(project):
    """Lets the project start with two trainings of each choice, and two are equal."""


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


def test_a_second_run_does_only_what_is_missing(project, trained):
    change(project, "height/tries.toml", "[1, 2, 3, 4]", "[1, 2, 3, 4, 5]")
    assert factory(project, "run") == 0
    assert [one["settings"].get("depth") for one in results(project)] == [
        *(None, 1, 2, 3, 4),
        5,
    ]


def test_failed_trainings_are_done_again_only_when_asked(project, trained):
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
    change(project, "height/tries.toml", "[1, 2, 3, 4]", "[1]")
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
def test_nothing_goes_on_working_after_a_training_was_stopped(
    project, monkeypatch, pipe
):
    # The training opens the pipe first, so the child has it from the start.
    child = "import time; print('started', flush=True); time.sleep(4); print('late')"
    start = (
        f"import subprocess, sys; subprocess.Popen([sys.executable, '-c', {child!r}],"
        f" stdout=open({str(pipe.path)!r}, 'w'))"
    )
    commit(project, "train.py", f"{start}\nimport time; time.sleep(60)")
    change(project, "height/plan.toml", "hours = 1", "hours = 0.00001")
    once_started(monkeypatch, pipe)
    assert factory(project, "run") == 0
    assert pipe.rest() == ""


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
def test_new_data_needs_new_trainings(project, trained, name):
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


def test_the_best_models_are_tested_once_on_the_kept_aside_data(
    project, trained, capsys
):
    assert factory(project, "final") == 0
    tests = [one for one in results(project) if one["kind"] == "test"]
    assert [one["settings"]["depth"] for one in tests] == [3, 2, 1] * 2
    assert [one["score"] for one in tests] == [None] * 3 + [0.4, 0.3, 0.2]
    assert factory(project, "final") == 0
    assert len(results(project)) == 11
    capsys.readouterr()
    assert factory(project, "run") == 1
    assert "no longer be fair" in capsys.readouterr().err


def test_a_broken_test_can_be_fixed_and_done_again(project, trained):
    commit(project, "test.py", "raise SystemExit(1)")
    assert factory(project, "final") == 0
    commit(project, "test.py", TEST)
    assert factory(project, "final") == 0
    statuses = [one["status"] for one in results(project) if one["kind"] == "test"]
    assert statuses == ["started"] * 3 + ["failed"] * 3 + ["done"] * 3


def test_the_final_test_waits_until_the_list_is_done(project, capsys):
    assert factory(project, "final") == 1
    assert "5 trainings are not done yet" in capsys.readouterr().err


def test_the_final_test_needs_the_models(project, trained, capsys):
    for path in project.glob("height/models/*-0"):
        for file in path.iterdir():
            file.unlink()
        path.rmdir()
    assert factory(project, "final") == 1
    assert "not on this computer" in capsys.readouterr().err


@pytest.mark.parametrize("change", ["edit", "remove", "add", "rename"])
def test_final_checks_saved_files_before_freezing_selection(project, trained, change):
    path = next(project.glob("height/models/*/model.txt"))
    if change == "edit":
        path.write_bytes(b"y" * path.stat().st_size)
    elif change == "remove":
        path.unlink()
    elif change == "add":
        (path.parent / "extra").touch()
    else:
        path.rename(path.with_suffix(".old"))

    before = results(project)
    assert factory(project, "final") == 1
    assert results(project) == before
    assert factory(project, "run") == 0
    after = results(project)
    assert len(after) == len(before) + 1
    assert path.parent.name == f"{after[-1]['id']}-{after[-1]['seed']}"
    assert factory(project, "final") == 0


def test_final_retry_checks_pending_files_without_retraining(project, trained):
    commit(project, "test.py", "raise SystemExit(1)")
    assert factory(project, "final") == 0
    before = results(project)
    next(project.glob("height/models/*/model.txt")).write_text("changed")
    assert factory(project, "final") == 1
    assert factory(project, "run") == 1
    assert results(project) == before


def test_legacy_training_markers_still_allow_final(project, trained):
    folder = project / "height"
    for record in experiment.load_results(folder):
        marker = training._maker(folder, record)
        if marker.exists():
            marker.write_text(training._identity(record))
    assert factory(project, "final") == 0


def delete_the_models(project):
    for path in project.glob("height/models/*/model.txt"):
        path.unlink()
        path.parent.rmdir()


def test_a_final_test_that_has_begun_needs_its_own_models(project, trained, capsys):
    commit(project, "test.py", "raise SystemExit(1)")
    assert factory(project, "final") == 0
    delete_the_models(project)
    before = results(project)
    capsys.readouterr()
    assert factory(project, "final") == 1
    # Training them again, as before the test, would no longer be fair.
    error = capsys.readouterr().err
    assert "test has begun" in error
    assert "go on with it on the computer that trained them" in error
    assert "trains them again" not in error
    assert results(project) == before


def test_results_that_cannot_be_read_are_not_taken_for_none(project, trained, capsys):
    path = project / "height/results.jsonl"
    damaged = path.read_bytes() + b"\xff\n"
    path.write_bytes(damaged)
    for part in ("run", "final", "compare"):
        capsys.readouterr()
        assert factory(project, part) == 1
        assert f"can't read {path}" in capsys.readouterr().err
    assert path.read_bytes() == damaged


def compare(project, capsys):
    capsys.readouterr()
    assert factory(project, "compare") == 0
    return capsys.readouterr().out


def test_the_comparison_shows_the_best_first_and_picks_no_winner(
    project, trained, capsys
):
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


def test_the_comparison_counts_the_failed_ones_it_leaves_out(project, capsys):
    depths = "[1, 2, 3, 4, 5, 6, 7, 8, 9]"
    change(project, "height/tries.toml", '"tree"', '["tree", "forest"]')
    change(project, "height/tries.toml", "[1, 2, 3, 4]", depths)
    change(project, "train.py", "depth == 4", "depth > 3")
    assert factory(project, "run") == 0
    page = compare(project, capsys)
    # Depths 4 to 9 fail with both models, and 10 of these 12 are shown.
    assert "- 12 failed or were not finished" in page
    assert page.count("ended with 3") == 10
    assert "\n  - 2 more failed.\n" in page


@pytest.mark.parametrize(
    ("size", "shown"),
    [
        (999, "999 bytes"),
        (1_000, "1 KB"),
        (25_000_000, "25 MB"),
        (1_500_000_000, "1.5 GB"),
        (2_000_000_000_000, "2000.0 GB"),
    ],
)
def test_the_comparison_shows_the_size_of_a_model(
    project, trained, capsys, size, shown
):
    change(project, "height/tries.toml", "depth = [1, 2, 3, 4]", "depth = 1")
    path = project / "height/results.jsonl"
    lines = [json.dumps(one | {"size": size}) for one in results(project)]
    path.write_text("\n".join(lines) + "\n")
    page = compare(project, capsys)
    assert page.count(f" | {shown} | ") == 2


def test_lower_can_be_better(project, capsys):
    change(project, "height/plan.toml", '"higher"', '"lower"')
    assert factory(project, "run") == 0
    rows = [
        line for line in compare(project, capsys).splitlines() if line.startswith("| 1")
    ]
    assert "simple" in rows[0]


def test_repeats_show_if_a_lead_can_be_luck(project, trained, capsys):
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


def test_changed_code_is_mentioned_but_a_longer_list_is_not(project, trained, capsys):
    change(project, "height/tries.toml", "[1, 2, 3, 4]", "[1, 2, 3, 4, 5]")
    assert factory(project, "run") == 0
    assert "code changed between trainings" not in compare(project, capsys)
    change(project, "height/tries.toml", "4, 5]", "4, 5, 6]")
    commit(project, "train.py", TRAIN + "# better\n")
    assert factory(project, "run") == 0
    assert "code changed between trainings" in compare(project, capsys)


def test_a_broken_line_in_the_results_is_named(project, trained, capsys):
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
def test_ending_the_program_also_ends_the_training(project, sign, pipe):
    late = (
        f"\nimport time\nwith open({str(pipe.path)!r}, 'w', buffering=1) as pipe:\n"
        "    print('started', file=pipe)\n    time.sleep(3)\n"
        "    print('late', file=pipe)\n"
    )
    commit(project, "train.py", TRAIN + late)
    run = "import sys; from software_factory.cli import main; sys.exit(main())"
    process = subprocess.Popen(
        [sys.executable, "-c", run, "experiment", "run", str(project / "height")],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    try:
        pipe.wait_for_start()
        process.send_signal(getattr(signal, sign))
        # The pipe ends once every program that could write in it is gone.
        assert pipe.rest() == ""
        _, err = process.communicate(timeout=30)
    finally:
        process.kill()
    assert process.returncode == 1
    assert err.decode().strip() == "error: stopped. Use the same command to go on"


def test_new_training_data_does_not_free_the_kept_aside_data(project, trained, capsys):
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


def test_files_that_the_computer_adds_are_not_data(project, trained):
    (project / "data/.DS_Store").write_text("x")
    assert factory(project, "run") == 0
    assert len(results(project)) == 5


def test_a_final_test_that_was_cut_off_still_counts_and_goes_on(
    project, trained, capsys, monkeypatch
):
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


def test_a_model_that_was_cut_off_is_never_tested(project, trained, monkeypatch):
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


def test_a_model_from_other_data_is_never_tested(project, trained, capsys):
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


def test_more_repeats_without_hours_say_what_to_do(project, trained, capsys):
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
    project, trained, capsys, name, old, new, problem
):
    assert factory(project, "final") == 0
    change(project, f"height/{name}.toml", old, new)
    assert factory(project, "compare") == 1
    assert problem in capsys.readouterr().err


def test_an_unfinished_final_test_is_shown_as_such(project, trained, capsys):
    commit(project, "test.py", "raise SystemExit(1)")
    capsys.readouterr()
    assert factory(project, "final") == 0
    assert "3 tests failed. Fix the test command" in capsys.readouterr().out
    assert "0 of 3 models have all their results" in compare(project, capsys)


def rewrite(project, edit):
    """Changes each result on the disk, so that no test has to wait for a time."""
    changed = results(project)
    for one in changed:
        edit(one)
    text = "".join(json.dumps(one) + "\n" for one in changed)
    (project / "height/results.jsonl").write_text(text)


@pytest.mark.parametrize(
    ("hours", "seconds", "shown"),
    [
        ("0.5", 0, "less than 1 second of at most 30 minutes"),
        ("0.5", 1, "1 second of at most 30 minutes"),
        ("0.5", 45, "45 seconds of at most 30 minutes"),
        ("0.5", 59.99, "1 minute of at most 30 minutes"),
        ("0.5", 144.8, "2.4 minutes of at most 30 minutes"),
        ("1.0", 3599.9, "1 hour of at most 1 hour"),
        ("2.5", 5400, "1.5 hours of at most 2.5 hours"),
    ],
)
def test_the_page_shows_the_time_in_a_fitting_unit(
    project, trained, capsys, hours, seconds, shown
):
    change(project, "height/plan.toml", "hours = 1", f"hours = {hours}")
    rewrite(project, lambda one: one.update(seconds=seconds / 5))
    page = compare(project, capsys)
    assert f"All trainings together took {shown}." in page
    assert "took 0.0" not in page


def named(project, *mistakes):
    """Lets each repeat name its own mistakes."""
    old = '"mistakes": ["short | people"]'
    change(project, "train.py", old, f'"mistakes": {list(mistakes)}[seed]')
    old = f"hours = 1\nrepeats = {len(mistakes)}"
    change(project, "height/plan.toml", "hours = 1", old)
    assert factory(project, "run") == 0


def mistakes_of_the_best(project, page):
    best = max((one for one in results(project) if one["score"]), key=score)["id"]
    start = f"- `{best}`: "
    lines = [line for line in page.splitlines() if line.startswith(start)]
    return [line.removeprefix(start) for line in lines]


def score(one):
    return one["score"]


def test_the_same_mistake_in_several_repeats_is_shown_once(project, capsys):
    named(
        project,
        ["9 read as 4 (1 time)", "3 read as 8 (3 times)", "in the dark"],
        ["3 read as 8 (2 times)", "1 read as 7 (5 times)"],
        ["3 read as 8 (4 times)", "in the dark", "1 read as 7 (5 times)"],
    )
    page = compare(project, capsys)
    assert mistakes_of_the_best(project, page) == [
        "3 read as 8, in 3 of 3 repeats (2 to 4 times each)",
        "in the dark, in 2 of 3 repeats",
        "1 read as 7, in 2 of 3 repeats (5 times each)",
        "9 read as 4, in 1 of 3 repeats (1 time each)",
    ]
    assert "Each mistake is shown once for each model" in page
    assert "with the number of repeats that named it" in page


def test_mistakes_that_differ_stay_apart(project, capsys):
    named(
        project,
        ["3 read as 8 (2 times)", "Worse for children (5%)", "(2 times)"],
        ["3 read as 5 (2 times)", "Worse for children (9%)", "(3 times)"],
    )
    assert mistakes_of_the_best(project, compare(project, capsys)) == [
        "3 read as 8, in 1 of 2 repeats (2 times each)",
        "Worse for children (5%), in 1 of 2 repeats",
        "(2 times), in 1 of 2 repeats",
        "3 read as 5, in 1 of 2 repeats (2 times each)",
        "Worse for children (9%), in 1 of 2 repeats",
        "(3 times), in 1 of 2 repeats",
    ]


def test_one_repeat_that_names_a_mistake_twice_counts_once(project, capsys):
    named(project, ["old (2 times)", "old (3 times)", "new", "new (2 times)"], [])
    assert mistakes_of_the_best(project, compare(project, capsys)) == [
        "old, in 1 of 2 repeats (2 to 3 times each)",
        # It didn't say how often each time, so the page doesn't either.
        "new, in 1 of 2 repeats",
    ]


def test_mistakes_of_the_final_test_are_counted_too(project, capsys):
    change(project, "test.py", "/ 10}", '/ 10, "mistakes": ["far away (2 times)"]}')
    named(project, ["short"], ["short"])
    assert factory(project, "final") == 0
    page = compare(project, capsys)
    assert mistakes_of_the_best(project, page) == [
        "far away, in 2 of 2 repeats (2 times each)"
    ]
    assert "Each mistake is shown once for each model" in page


def equal(project, *worth, repeats=2):
    """Trains with depth 0 to 3 worth this much. Depth 0 is the simple model."""
    change(project, "height/plan.toml", "hours = 1", f"hours = 1\nrepeats = {repeats}")
    change(
        project,
        "train.py",
        '"depth", 0)',
        f'"depth", 0)\nif depth < 4: depth = {worth}[depth]',
    )
    assert factory(project, "run") == 0


def id_of(project, depth):
    for one in results(project):
        if one["settings"].get("depth", 0) == depth:
            return one["id"]


def about_the_same(page):
    marks = ("**Probably the same", "**Same results in training")
    return [line for line in page.splitlines() if line.startswith(marks)]


def test_equal_choices_are_named_before_they_use_up_the_final_test(
    project, two_equal, capsys
):
    [line] = about_the_same(compare(project, capsys))
    assert f"`{id_of(project, 1)}` and `{id_of(project, 2)}` got exactly" in line
    assert "the same score and mistakes in every repeat" in line
    assert "They differ only in depth" in line
    assert "use up 2 of the 3 places" in line
    assert "`tries.toml`, not just another value of depth" in line
    assert "1 such try is needed" in line
    # The page only warns. Both still get the final test, and are named after it.
    assert factory(project, "final") == 0
    tests = [one for one in results(project) if one["status"] == "started"]
    assert [one["settings"]["depth"] for one in tests] == [3, 3, 1, 1, 2, 2]
    [line] = about_the_same(compare(project, capsys))
    assert line.startswith("**Probably the same model:**")
    assert "places" not in line


@pytest.mark.parametrize(
    ("worth", "warning"),
    [
        ((0, 1, 3, 3), "use up 2 of the 3 places"),
        ((0, 3, 3, 3), "use up 3 of the 3 places"),
        ((0, 0, 2, 3), None),
    ],
)
def test_the_warning_fits_the_places_of_equal_choices(project, capsys, worth, warning):
    equal(project, *worth)
    [line] = about_the_same(compare(project, capsys))
    if warning:
        assert warning in line
        assert "2 such tries are needed" in line
    else:
        assert "differ only in model and depth, so these seem" in line
        assert "places" not in line


def test_only_two_choices_have_only_two_places(project, capsys):
    change(project, "height/tries.toml", "[1, 2, 3, 4]", "[1]")
    equal(project, 1, 1, repeats=1)
    [line] = about_the_same(compare(project, capsys))
    assert "in their only training" in line
    assert "use up 2 of the 2 places" in line


@pytest.mark.parametrize("part", [{"score": 0.6000001}, {"mistakes": ["other"]}])
def test_one_difference_in_one_repeat_is_enough_to_be_not_the_same(
    project, two_equal, capsys, part
):
    other = id_of(project, 2)
    rewrite(
        project,
        lambda one: one.update(part if one["id"] == other and one["seed"] else {}),
    )
    assert about_the_same(compare(project, capsys)) == []


def test_different_final_tests_show_that_equal_choices_are_not_the_same(
    project, two_equal, capsys
):
    assert factory(project, "final") == 0
    first, second = id_of(project, 1), id_of(project, 2)

    def edit(one):
        if (one["kind"], one["status"], one["id"]) == ("test", "done", second):
            one["score"] += 0.1

    rewrite(project, edit)
    [line] = about_the_same(compare(project, capsys))
    assert line.startswith("**Same results in training:**")
    assert f"But the final tests of `{first}` and `{second}` differ" in line
    assert "so they are not the same model" in line
    assert "no difference here" not in line


def test_a_repeated_final_test_is_compared_by_its_seed(project, two_equal, capsys):
    change(
        project,
        "test.py",
        "size / 10",
        'size / 10 + int(os.environ["FACTORY_MODEL"][-1])',
    )
    assert factory(project, "final") == 0
    second = id_of(project, 2)
    lines = results(project)
    # As if seed 0 had failed first and was tested again after seed 1.
    late = [
        one
        for one in lines
        if (one["id"], one["seed"], one["kind"]) == (second, 0, "test")
    ]
    lines = [one for one in lines if one not in late] + late
    text = "".join(json.dumps(one) + "\n" for one in lines)
    (project / "height/results.jsonl").write_text(text)
    [line] = about_the_same(compare(project, capsys))
    assert line.startswith("**Probably the same model:**")


def test_results_without_mistakes_and_details_still_give_a_page(
    project, two_equal, capsys
):

    def edit(one):
        del one["mistakes"], one["details"]

    rewrite(project, edit)
    page = compare(project, capsys)
    [line] = about_the_same(page)
    assert "exactly the same score in every repeat" in line
    assert "Only the scores were compared" in line
    assert "The project didn't save this" in page


def test_very_many_equal_choices_do_not_fill_the_page(project, capsys):
    old = "depth = { from = 1, to = 9 }"
    change(project, "height/plan.toml", old, "depth = { from = 1, to = 99 }")
    change(project, "height/tries.toml", "[1, 2, 3, 4]", str(list(range(1, 25))))
    change(project, "train.py", '"depth", 0)', '"depth", 0) + 9')
    assert factory(project, "run") == 0

    def edit(worth):
        return lambda one: one.update(score=worth(one["settings"].get("depth", 0)))

    rewrite(project, edit(lambda depth: 1))
    [line] = about_the_same(compare(project, capsys))
    assert line.count("`") == 2 * 10 + 4  # Ten ids, a file and a command.
    assert " and 15 more got exactly" in line
    rewrite(project, edit(lambda depth: depth // 2))
    page = compare(project, capsys)
    assert len(about_the_same(page)) == 10
    assert "And 2 more groups with the same results." in page


def scored(project, *scores):
    """Trains depth 0, 1 and so on. Each has its own score for each seed."""
    repeats = len(scores[0])
    change(project, "height/plan.toml", "hours = 1", f"hours = 1\nrepeats = {repeats}")
    depths = ",".join(str(depth) for depth in range(1, len(scores)))
    change(project, "height/tries.toml", "[1, 2, 3, 4]", f"[{depths}]")
    change(project, "train.py", "depth == 4", "depth == 40")
    worth = "0.5 + depth / 10 + seed / 100"
    change(project, "train.py", worth, f"{list(scores)}[depth][seed]")
    assert factory(project, "run") == 0


def repeat_by_repeat(project, page):
    """The lines that compare two models, with the depth instead of the id."""
    lines = [line for line in page.splitlines() if " was better than " in line]
    for depth in {one["settings"].get("depth", 0) for one in results(project)}:
        lines = [line.replace(id_of(project, depth), str(depth)) for line in lines]
    return lines


SAME_DATA = "All repeats of the final test used the same kept-aside data."
AVERAGES = "are averages over the repeats in training"


@pytest.mark.parametrize("better", ["higher", "lower"])
def test_close_models_are_compared_repeat_by_repeat(project, capsys, better):
    scores = [
        (0.9, 0.5, 0.7, 0.8),  # The first one, 0.725 on average.
        (0.8, 0.6, 0.6, 0.7),  # Worse, better, worse, worse.
        (0.9, 0.6, 0.6, 0.7),  # The same in the first repeat.
        (0.9, 0.5, 0.6, 0.6),  # The same in two repeats.
        (0.1, 0.2, 0.3, 0.4),  # Too far away to be close.
    ]
    if better == "lower":
        change(project, "height/plan.toml", '"higher"', '"lower"')
        scores = [tuple(1 - score for score in one) for one in scores]
    scored(project, *scores)
    page = compare(project, capsys)
    assert repeat_by_repeat(project, page) == [
        "- `0` was better than `2` in 2 of 4 repeats, and 1 was equal",
        "- `0` was better than `1` in 3 of 4 repeats",
        "- `0` was better than `3` in 2 of 4 repeats, and 2 were equal",
    ]
    assert "if the project uses the seed in the same way for every choice" in page
    assert "Even a win in every repeat can be luck." in page
    assert "proven" not in page.lower()
    assert "certain" not in page.lower()


def test_repeats_are_paired_by_their_seed(project, capsys):
    scored(project, (0.9, 0.5, 0.7), (0.8, 0.4, 0.6))
    page = compare(project, capsys)
    assert repeat_by_repeat(project, page) == [
        "- `0` was better than `1` in 3 of 3 repeats"
    ]
    # As if one choice was trained in another order, after a failure.
    lines = results(project)
    lines = [one for one in lines if "depth" in one["settings"]][::-1] + [
        one for one in lines if "depth" not in one["settings"]
    ]
    text = "".join(json.dumps(one) + "\n" for one in lines)
    (project / "height/results.jsonl").write_text(text)
    assert compare(project, capsys) == page


def test_equal_scores_in_every_repeat_are_no_win(project, capsys):
    scored(project, (0.5, 0.5), (0.5, 0.5))
    assert repeat_by_repeat(project, compare(project, capsys)) == [
        "- `0` was better than `1` in 0 of 2 repeats, and 2 were equal"
    ]


def test_one_repeat_has_nothing_to_compare_or_average(project, capsys):
    scored(project, (0.9,), (0.8,), (0.7,))
    assert factory(project, "final") == 0
    page = compare(project, capsys)
    assert "Each model was trained once" in page
    assert "one to trust" in page
    assert "Repeat by repeat" not in page
    assert repeat_by_repeat(project, page) == []
    assert AVERAGES not in page
    assert SAME_DATA not in page


def test_at_most_ten_close_choices_are_compared(project, capsys):
    change(project, "height/plan.toml", "to = 9", "to = 99")
    scored(project, *[(0.9 - depth / 1000, 0.1) for depth in range(13)])
    page = compare(project, capsys)
    assert " and 2 more overlap" in page
    lines = repeat_by_repeat(project, page)
    assert len(lines) == 10
    assert lines[-1] == "- `0` was better than `10` in 1 of 2 repeats, and 1 was equal"


def test_winning_more_repeats_changes_no_order_and_no_finalist(project, capsys):
    # Depth 1 wins two of three repeats, but depth 0 has the better average.
    scored(project, (0.9, 0.5, 0.5), (0.5, 0.6, 0.6), (0.5, 0.5, 0.6), (0.5, 0.5, 0.5))
    page = compare(project, capsys)
    assert repeat_by_repeat(project, page)[0] == (
        "- `0` was better than `1` in 1 of 3 repeats"
    )
    rows = [line for line in page.splitlines() if line.startswith("| ")][2:]
    ids = [id_of(project, depth) for depth in range(4)]
    assert [id for id, row in zip(ids, rows, strict=True) if id in row] == ids
    assert factory(project, "final") == 0
    tests = [one["id"] for one in results(project) if one["status"] == "started"]
    assert tests == [id for id in ids[:3] for _ in range(3)]


def test_the_page_says_that_details_are_averages(project, capsys):
    change(
        project,
        "train.py",
        '"answers per second": 100',
        '"answers per second": 100, "largest | error": seed',
    )
    scored(project, (0.9, 0.5), (0.8, 0.4))
    page = compare(project, capsys)
    names = '"answers per second" and "largest \\| error"'
    assert f"The numbers under {names} {AVERAGES}." in page
    rewrite(project, lambda one: one.pop("details"))
    assert AVERAGES not in compare(project, capsys)


def test_the_page_says_that_the_kept_aside_data_was_always_the_same(project, capsys):
    scored(project, (0.9, 0.5), (0.8, 0.4))
    assert SAME_DATA not in compare(project, capsys)
    # The test of one model fails at first, so only the other one shows a range.
    fails = 'if size == 2: raise SystemExit(1)\nPath(os.environ["FACTORY_RESULT"])'
    change(project, "test.py", 'Path(os.environ["FACTORY_RESULT"])', fails)
    assert factory(project, "final") == 0
    page = compare(project, capsys)
    assert "1 of 2 models have all their results" in page
    assert SAME_DATA in page
    commit(project, "test.py", TEST)
    assert factory(project, "final") == 0
    page = compare(project, capsys)
    assert "one to trust" in page
    assert page.count(SAME_DATA) == 1


def planned(project, capsys):
    """What factory experiment plan says about the time, below the overview."""
    capsys.readouterr()
    assert factory(project, "plan") == 0
    overview, found, rest = capsys.readouterr().out.rpartition("\n\n")
    assert found and "To try:" in overview
    return rest


def test_the_plan_guesses_the_time_of_what_is_left(project, capsys):
    change(project, "height/tries.toml", "[1, 2, 3, 4]", "[1, 2, 3]")
    assert factory(project, "run") == 0
    times = iter([60, 120, 180, 240])
    rewrite(project, lambda one: one.update(seconds=next(times)))
    change(project, "height/tries.toml", "[1, 2, 3]", "[1, 2, 3, 5, 6]")
    assert planned(project, capsys) == (
        "Rough guess: the 2 trainings that are left take about 5 minutes.\n"
        "  Based on 4 finished trainings on the same data: 2.5 minutes on average, "
        "the shortest 1 minute, the longest 4 minutes.\n"
        "  Other settings can take much longer.\n"
        "  It fits: 50 minutes of the plan's 1 hour are left.\n"
    )
    change(project, "height/plan.toml", "hours = 1", "hours = 0.2")
    assert (
        "It doesn't fit: 2 minutes of the plan's 12 minutes are left, not enough for "
        "one training."
    ) in planned(project, capsys)
    change(project, "height/plan.toml", "hours = 0.2", "hours = 0.1")
    text = planned(project, capsys)
    assert "the 2 trainings that are left take about 5 minutes." in text
    assert "the shortest 1 minute, the longest 4 minutes." in text
    assert "It doesn't fit, because no time is left." in text


def test_a_failed_training_is_not_used_for_the_guess(project, trained, capsys):
    rewrite(
        project,
        lambda one: one.update(seconds=1800 if one["status"] == "failed" else 60),
    )
    change(project, "height/tries.toml", "[1, 2, 3, 4]", "[1, 2, 3, 4, 5]")
    text = planned(project, capsys)
    assert "the 1 training that is left takes about 1 minute." in text
    assert "Based on 4 finished trainings" in text
    assert "the longest 1 minute." in text
    assert "26 minutes of the plan's 1 hour are left" in text


def test_a_stopped_training_is_still_left(project, trained, capsys):

    def stop(one):
        if one["status"] == "failed":
            one["status"] = "stopped"

    rewrite(project, stop)
    assert "the 1 training that is left" in planned(project, capsys)


@pytest.mark.parametrize("name", ["data/one.csv", "kept/test.csv"])
def test_the_guess_needs_trainings_on_the_same_data(project, trained, capsys, name):
    commit(project, name, "7,8\n")
    text = planned(project, capsys)
    assert "Can't guess yet" in text
    assert "Those on older data don't count" in text


def test_without_results_the_plan_suggests_to_try_a_few(project, capsys):
    git(project, "rm", "-r", "data")
    git(project, "commit", "-m", "The data is on another computer")
    text = planned(project, capsys)
    assert "Can't guess yet" in text
    assert "Try a few first: use factory experiment run" in text
    assert "1 hour of the plan's 1 hour is left" in text


def test_saved_results_without_their_data_give_no_guess(project, trained, capsys):
    rewrite(project, lambda one: one.update(seconds=60))
    git(project, "rm", "-r", "data")
    git(project, "commit", "-m", "The data is on another computer")
    text = planned(project, capsys)
    assert "Can't guess how long it takes" in text
    assert "the data data is not here" in text
    assert "55 minutes of the plan's 1 hour are left" in text


def test_nothing_left_needs_no_guess(project, trained, capsys):
    text = planned(project, capsys)
    assert "every training on the list has a result" in text
    assert "--again" in text


def test_after_the_final_test_the_plan_guesses_nothing(project, trained, capsys):
    assert factory(project, "final") == 0
    change(project, "height/tries.toml", "[1, 2, 3, 4]", "[1, 2, 3, 4, 5]")
    text = planned(project, capsys)
    assert "the final test has started, so 1 training on the list can't" in text
    assert "Rough guess" not in text


def test_the_plan_names_a_broken_line_in_the_results(project, capsys):
    (project / "height/results.jsonl").write_text("{}\n")
    assert factory(project, "plan") == 1
    assert "line 1 is not a result" in capsys.readouterr().err


def test_the_guess_changes_no_file_and_no_order(project, capsys):
    change(project, "height/plan.toml", "hours = 1", "hours = 1\nrepeats = 2")
    change(project, "height/tries.toml", "[1, 2, 3, 4]", "[3, 1]")
    assert factory(project, "run") == 0
    # As if it was stopped after three.
    path = project / "height/results.jsonl"
    path.write_text("".join(path.read_text().splitlines(keepends=True)[:3]))

    def files():
        found = (project / "height").rglob("*")
        return {
            one: (one.stat().st_mtime_ns, one.read_bytes())
            for one in found
            if one.is_file()
        }

    before = files()
    assert "the 3 trainings that are left" in planned(project, capsys)
    assert files() == before
    assert factory(project, "run") == 0
    order = [(one["settings"].get("depth"), one["seed"]) for one in results(project)]
    assert order == [(None, 0), (None, 1), (3, 0), (3, 1), (1, 0), (1, 1)]


SIMPLE = 'settings = { model = "line" }'
MARK = "\nsimple = true"


def mark(project, settings=SIMPLE):
    change(project, "height/tries.toml", settings, settings + MARK)


def long_list(project, better="higher"):
    """Twelve choices that work. The simple guess is the worst of them."""
    change(project, "height/plan.toml", "to = 9", "to = 99")
    change(project, "height/tries.toml", "[1, 2, 3, 4]", str(list(range(5, 16))))
    if better == "lower":
        change(project, "height/plan.toml", '"higher"', '"lower"')
        change(project, "train.py", "0.5 + depth / 10", "9 - depth / 10")


def rows(page):
    """The place, the model, the score and the final score of each row."""
    lines = [line for line in page.splitlines() if line.startswith("| ")][2:]
    cells = [line.strip("| ").split(" | ") for line in lines]
    return [(int(one[0]), one[1], one[3], one[4]) for one in cells]


def about_the_simple_guess(page):
    marks = (
        "**Compared with the simple",
        "**No other choice did",
        "**The simple guess",
    )
    return [line for line in page.splitlines() if line.startswith(marks)]


def depths_in_the_final_test(project, status="done"):
    return [
        one["settings"].get("depth", 0)
        for one in results(project)
        if (one["kind"], one["status"]) == ("test", status)
    ]


@pytest.mark.parametrize(
    ("old", "new", "problem"),
    [
        (
            "[1, 2, 3, 4] }",
            f"1 }}{MARK}",
            "only one try can be the simple guess, but these are marked: 1, 2",
        ),
        (
            '"tree", depth = [1, 2, 3, 4] }',
            f'"line" }}{MARK}',
            "only one try can be the simple guess, but these are marked: 1, 2",
        ),
        (MARK, "\nsimple = 'yes'", "try 1: simple must be true or false"),
        (MARK, "\nsimple = 1", "try 1: simple must be true or false"),
        (MARK, f"{MARK}\neasy = true", "Only simple may be added"),
        (
            '{ model = "line" }',
            '{ model = ["line", "tree"], depth = [7, 8] }',
            "try 1: the simple guess must be one choice of settings, not 4",
        ),
    ],
)
def test_a_wrong_mark_is_refused(project, capsys, old, new, problem):
    mark(project)
    change(project, "height/tries.toml", old, new)
    assert factory(project, "run") == 1
    assert problem in capsys.readouterr().err
    assert not (project / "height/results.jsonl").exists()


def test_the_plan_names_the_simple_guess(project, capsys):
    change(project, "height/tries.toml", SIMPLE, f"{SIMPLE}\nsimple = false")
    assert factory(project, "plan") == 0
    assert "Simple guess" not in capsys.readouterr().out
    change(project, "height/tries.toml", "simple = false", "simple = true")
    # A list with one value is still one choice.
    change(project, "height/tries.toml", '"line"', '["line"]')
    assert factory(project, "plan") == 0
    assert "Simple guess to beat: model line\n" in capsys.readouterr().out


@pytest.mark.parametrize("first", [True, False])
def test_a_mark_counts_also_if_another_entry_has_the_same_settings(
    project, capsys, first
):
    text = (project / "height/tries.toml").read_text()
    marked = text.replace(SIMPLE, SIMPLE + MARK)
    commit(project, "height/tries.toml", marked + text if first else text + marked)
    assert factory(project, "plan") == 0
    out = capsys.readouterr().out
    assert "To try: 5 choices" in out
    assert "Simple guess to beat: model line\n" in out


@pytest.mark.parametrize("better", ["higher", "lower"])
def test_a_simple_guess_far_down_is_shown_and_tested_too(project, capsys, better):
    long_list(project, better)
    mark(project)
    if better == "lower":
        change(project, "test.py", "size / 10", "9 - size / 10")
    assert factory(project, "run") == 0
    page = compare(project, capsys)
    simple, best = id_of(project, 0), id_of(project, 15)
    found = rows(page)
    assert [place for place, *_ in found] == [*range(1, 11), 12]
    assert found[-1][1] == f"simple (`{simple}`), the simple guess"
    assert page.count(", the simple guess |") == 1
    assert "\n1 more did worse than the first 10 and aren't shown.\n" in page
    low, high = ("0.5", "2") if better == "higher" else ("9", "7.5")
    assert about_the_simple_guess(page) == [
        f"**Compared with the simple guess:** in the first scores, the first model "
        f"(`{best}`) has {high} and the simple guess (`{simple}`) has {low}, so the "
        "first model is better by 1.5."
    ]
    # Its model must still be there, although others are far better.
    assert (project / f"height/models/{simple}-0/model.txt").exists()
    assert factory(project, "final") == 0
    assert depths_in_the_final_test(project) == [15, 14, 13, 0]
    assert depths_in_the_final_test(project, "started") == [15, 14, 13, 0]
    page = compare(project, capsys)
    low, high = ("0.1", "1.6") if better == "higher" else ("8.9", "7.4")
    assert rows(page)[-1][3] == low
    assert about_the_simple_guess(page) == [
        f"**Compared with the simple guess:** on the kept-aside data, the first model "
        f"(`{best}`) has {high} and the simple guess (`{simple}`) has {low}, so the "
        "first model is better by 1.5."
    ]
    # A tested model stays on the page, also without the mark.
    change(project, "height/tries.toml", MARK, "")
    page = compare(project, capsys)
    assert rows(page)[-1][0::3] == (12, low)
    assert about_the_simple_guess(page) == []


def test_every_repeat_of_the_simple_guess_is_tested(project):
    long_list(project)
    mark(project)
    change(project, "height/plan.toml", "hours = 1", "hours = 1\nrepeats = 2")
    assert factory(project, "run") == 0
    assert factory(project, "final") == 0
    assert depths_in_the_final_test(project) == [15, 15, 14, 14, 13, 13, 0, 0]


def test_with_eleven_choices_none_is_hidden(project, capsys):
    long_list(project)
    mark(project)
    change(project, "height/tries.toml", "[5, ", "[")
    assert factory(project, "run") == 0
    page = compare(project, capsys)
    assert [place for place, *_ in rows(page)] == list(range(1, 12))
    assert "aren't shown" not in page


def test_a_simple_guess_among_the_best_ten_is_shown_once(project, capsys):
    # Thirteen choices. The marked one has depth 13, and three are better.
    long_list(project)
    change(project, "height/tries.toml", ", 13, 14, 15]", "]")
    text = (project / "height/tries.toml").read_text()
    tree = SIMPLE.replace('"line"', '"tree", depth = 13')
    more = SIMPLE.replace('"line"', '"tree", depth = [14, 15, 16]')
    entry = '\n[[try]]\nname = "{}"\nwhy = "why"\n{}\n'
    added = entry.format("chosen", tree + MARK) + entry.format("more", more)
    commit(project, "height/tries.toml", text + added)
    assert factory(project, "run") == 0
    page = compare(project, capsys)
    assert [place for place, *_ in rows(page)] == list(range(1, 11))
    assert [place for place, name, *_ in rows(page) if "simple guess" in name] == [4]
    assert "\n3 more did worse and aren't shown.\n" in page
    assert factory(project, "final") == 0
    assert depths_in_the_final_test(project) == [16, 15, 14, 13]


def test_a_simple_guess_among_the_best_three_is_tested_once(project, capsys):
    change(project, "height/tries.toml", "[1, 2, 3, 4]", "[1, 2]")
    mark(project)
    assert factory(project, "run") == 0
    assert factory(project, "final") == 0
    assert depths_in_the_final_test(project) == [2, 1, 0]
    assert [place for place, *_ in rows(compare(project, capsys))] == [1, 2, 3]


def test_a_simple_guess_that_is_first_is_said_to_be_unbeaten(project, capsys):
    change(project, "height/plan.toml", '"higher"', '"lower"')
    mark(project)
    assert factory(project, "run") == 0
    simple = id_of(project, 0)
    assert about_the_simple_guess(compare(project, capsys)) == [
        "**No other choice did better in training than the simple guess** "
        f"(`{simple}`)."
    ]


@pytest.mark.parametrize(
    ("written", "end"),
    [
        (
            "1 - size / 10",
            "has 0.6 and {} has 0.9, so the first model is worse by 0.3.",
        ),
        ("0.7", "has 0.7 and {} has 0.7, so the first model is just as good."),
        # Both look like 0.7, but they aren't the same.
        (
            "0.7 + size / 1e6",
            "has 0.7 and {} has 0.7, so the first model is better by 3e-06.",
        ),
    ],
)
def test_the_page_says_if_the_simple_guess_wins_the_final_test(
    project, trained, capsys, written, end
):
    mark(project)
    change(project, "test.py", "size / 10", written)
    assert factory(project, "run") == 0
    assert factory(project, "final") == 0
    [line] = about_the_simple_guess(compare(project, capsys))
    assert "on the kept-aside data" in line
    assert line.endswith(end.format(f"the simple guess (`{id_of(project, 0)}`)"))


def test_an_unfinished_final_test_leaves_the_first_scores(
    project, trained, capsys, monkeypatch
):
    mark(project)
    assert factory(project, "run") == 0
    real = training._shell
    monkeypatch.setattr(training, "_shell", _interrupted_at(4, real))
    assert factory(project, "final") == 1
    page = compare(project, capsys)
    assert "3 of 4 models have all their results" in page
    [line] = about_the_simple_guess(page)
    assert "in the first scores" in line
    assert line.endswith("so the first model is better by 0.3.")
    monkeypatch.setattr(training, "_shell", real)
    assert factory(project, "final") == 0
    assert depths_in_the_final_test(project) == [3, 2, 1, 0]


def test_a_choice_that_is_marked_later_is_trained_again_for_the_final_test(
    project, trained, capsys
):
    simple = id_of(project, 0)
    assert not (project / f"height/models/{simple}-0").exists()
    mark(project)
    capsys.readouterr()
    assert factory(project, "final") == 1
    err = capsys.readouterr().err
    assert f"the models of {simple} are not on this computer" in err
    assert factory(project, "run") == 0
    assert len(results(project)) == 6
    assert factory(project, "final") == 0
    assert depths_in_the_final_test(project) == [3, 2, 1, 0]


def test_a_simple_guess_that_failed_stops_the_final_test_before_it_starts(
    project, capsys
):
    change(project, "height/tries.toml", "[1, 2, 3, 4]", "[1, 2, 3]")
    simple = SIMPLE.replace('"line"', '"tree", depth = 4')
    change(project, "height/tries.toml", SIMPLE, simple + MARK)
    assert factory(project, "run") == 0
    [line] = about_the_simple_guess(compare(project, capsys))
    assert "has no score" in line
    assert "can't be compared" in line
    assert factory(project, "final") == 1
    err = capsys.readouterr().err
    assert "run --again, or take the mark simple = true away" in err
    assert depths_in_the_final_test(project, "started") == []
    change(project, "train.py", "depth == 4", "depth == 40")
    assert factory(project, "run", "--again") == 0
    assert factory(project, "final") == 0
    assert depths_in_the_final_test(project) == [4, 3, 2]


LATE = "The final test started without the simple guess"


def test_a_mark_after_the_final_test_tests_nothing_and_is_explained(
    project, trained, capsys
):
    assert factory(project, "final") == 0
    before = results(project)
    capsys.readouterr()
    assert factory(project, "final") == 0
    assert LATE not in capsys.readouterr().out
    mark(project)
    assert factory(project, "final") == 0
    assert LATE in capsys.readouterr().out
    assert results(project) == before
    [line] = about_the_simple_guess(compare(project, capsys))
    assert "in the first scores" in line
    assert f"{LATE}, so it can't be tested any more." in line


def test_a_mark_during_the_final_test_does_not_join_it(
    project, trained, capsys, monkeypatch
):
    real = training._shell
    monkeypatch.setattr(training, "_shell", _interrupted_at(2, real))
    assert factory(project, "final") == 1
    monkeypatch.setattr(training, "_shell", real)
    mark(project)
    capsys.readouterr()
    assert factory(project, "final") == 0
    assert LATE in capsys.readouterr().out
    assert depths_in_the_final_test(project) == [3, 2, 1]
    assert depths_in_the_final_test(project, "started") == [3, 2, 1]


def test_the_list_in_the_docs_marks_one_simple_guess(tmp_path):
    docs = Path(__file__).parents[1] / "docs" / "experiments.md"
    blocks = re.findall(r"```toml\n(.*?)```", docs.read_text("utf-8"), re.DOTALL)
    for name, text in zip(("plan.toml", "tries.toml"), blocks, strict=True):
        (tmp_path / name).write_text(text)
    tries = experiment.load_tries(tmp_path, experiment.load_plan(tmp_path))
    assert [one.name for one in tries if one.simple] == ["simple"]


def only_the_simple_guess_saves(project, detail):
    old = '"details": {"answers per second": 100}'
    new = f'"details": {{}} if depth else {{"{detail}": seed}}'
    change(project, "train.py", old, new)


def test_a_simple_guess_below_the_best_ten_fits_the_repeat_by_repeat_part(
    project, capsys
):
    only_the_simple_guess_saves(project, "largest error")
    change(project, "height/plan.toml", "to = 9", "to = 99")
    mark(project)
    # Depth 1 is the best one, and all others are close to it. Depth 0 is the last one.
    trees = [(0.9 - depth / 1000, 0.1) for depth in range(1, 13)]
    scored(project, (0.8, 0.1), *trees)
    page = compare(project, capsys)
    assert [place for place, *_ in rows(page)] == [*range(1, 11), 13]
    # Only the row of the simple guess has this column.
    assert f'The numbers under "largest error" {AVERAGES}.' in page
    assert " and 2 more overlap" in page
    assert repeat_by_repeat(project, page) == [
        f"- `1` was better than `{depth}` in 1 of 2 repeats, and 1 was equal"
        for depth in range(2, 12)
    ]
    assert len(about_the_simple_guess(page)) == 1
    assert factory(project, "final") == 0
    page = compare(project, capsys)
    tested = [place for place, *_, final in rows(page) if final != "not tested"]
    assert tested == [1, 2, 3, 13]
    assert "The final test isn't finished" not in page
    assert page.count(SAME_DATA) == 1


def test_a_simple_guess_among_the_close_ones_gets_one_line(project, capsys):
    only_the_simple_guess_saves(project, "largest error")
    mark(project)
    scored(project, (0.8, 0.6), (0.9, 0.55), (0.7, 0.6))
    page = compare(project, capsys)
    assert repeat_by_repeat(project, page) == [
        "- `1` was better than `0` in 1 of 2 repeats",
        "- `1` was better than `2` in 1 of 2 repeats",
    ]
    assert page.count(f'"largest error" {AVERAGES}.') == 1
    assert len(about_the_simple_guess(page)) == 1


def test_a_simple_guess_in_first_place_is_compared_with_the_others(project, capsys):
    mark(project)
    scored(project, (0.9, 0.6), (0.8, 0.65))
    page = compare(project, capsys)
    assert repeat_by_repeat(project, page) == [
        "- `0` was better than `1` in 1 of 2 repeats"
    ]
    assert "**No other choice did better in training than the simple guess**" in page


@pytest.mark.parametrize("ending", [b"", b"\n", b"\r\n"])
def test_resume_final_after_last_training_with_or_without_newline(
    project, trained, ending
):
    folder = project / "height"
    path = folder / experiment.RESULTS
    original = path.read_bytes().rstrip() + ending
    path.write_bytes(original)
    assert factory(project, "final") == 0
    assert path.read_bytes().startswith(original)
    history = experiment.load_results(folder)
    assert [r.status for r in history if r.kind == "test"] == ["started"] * 3 + [
        "done"
    ] * 3
    assert factory(project, "run") == 1


@pytest.mark.parametrize("step", ["run", "final"])
def test_damaged_last_record_blocks_resume(project, trained, step, monkeypatch, capsys):
    path = project / "height" / experiment.RESULTS
    damaged = path.read_bytes() + b'{"private-marker":'
    path.write_bytes(damaged)
    monkeypatch.setattr(training, "_shell", lambda *a: pytest.fail("ran a command"))
    assert factory(project, step) == 1
    error = capsys.readouterr().err
    assert "line 6" in error and "private-marker" not in error
    assert path.read_bytes() == damaged


@pytest.mark.parametrize(
    "bad",
    [
        {"seconds": -3600},
        {"seed": -1},
        {"size": -1},
        {"mistakes": "private-marker"},
        {"mistakes": {"private-marker": 2}},
    ],
)
def test_invalid_history_cannot_extend_budget(project, trained, bad, capsys):
    rewrite(project, lambda row: row.update(bad))
    before = results(project)
    assert factory(project, "run", "--again") == 1
    err = capsys.readouterr().err
    assert "line 1 is not a result" in err and "private-marker" not in err
    assert results(project) == before


def test_zero_resources_and_negative_score_are_valid(project, trained):
    rewrite(project, lambda row: row.update(seconds=0, size=0))
    path = project / "height" / experiment.RESULTS
    rows = results(project)
    rows[0]["score"] = -2.5
    path.write_text("\n".join(map(json.dumps, rows)))
    saved = experiment.load_results(path.parent)
    assert saved[0].score == -2.5
    assert experiment.used_hours(saved) == 0


def test_duplicate_history_fields_cannot_change_score(project, trained, capsys):
    path = project / "height" / experiment.RESULTS
    path.write_text('{"score": -1, ' + path.read_text()[1:])
    assert factory(project, "compare") == 1
    assert "line 1 is not a result" in capsys.readouterr().err


@pytest.mark.parametrize(
    "payload",
    [
        '{"score": 0, "score": 1}',
        '{"score": 1, "details": {"private-marker": 0, "private-marker": 1}}',
    ],
)
def test_repeated_command_result_fields_count_as_failed(project, payload):
    commit(
        project,
        "train.py",
        "import os, pathlib\n"
        f'pathlib.Path(os.environ["FACTORY_RESULT"]).write_text({payload!r})',
    )
    assert factory(project, "run") == 0
    for row in results(project):
        assert row["status"] == "failed"
        assert row["score"] is None and "private-marker" not in row["why"]


def test_interrupt_preparing_second_finalist_keeps_training_history(
    project, trained, monkeypatch
):
    path = project / "height" / experiment.RESULTS
    original = path.read_bytes()
    record = training._record
    calls = 0

    def interrupt(*args):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise KeyboardInterrupt
        return record(*args)

    with monkeypatch.context() as patch:
        patch.setattr(training, "_record", interrupt)
        patch.setattr(training, "_shell", lambda *a: pytest.fail("test started"))
        assert factory(project, "final") == 1
    assert path.read_bytes() == original
    assert factory(project, "final") == 0
    assert depths_in_the_final_test(project) == [3, 2, 1]


def test_failed_finalist_checkpoint_does_not_start_a_test(
    project, trained, monkeypatch
):
    folder = project / "height"
    path = folder / experiment.RESULTS
    before = path.read_bytes()
    files = set(folder.rglob("*"))

    def fail(source, target):
        assert target == path
        assert source.read_bytes().startswith(before)
        raise OSError(28, "simulated disk full")

    monkeypatch.setattr(Path, "replace", fail)
    monkeypatch.setattr(training, "_shell", lambda *a: pytest.fail("test started"))
    assert factory(project, "final") == 1
    assert path.read_bytes() == before
    assert set(folder.rglob("*")) == files


def test_interruption_after_checkpoint_freezes_every_finalist(
    project, trained, monkeypatch
):
    def interrupt(*args):
        raise KeyboardInterrupt

    with monkeypatch.context() as patch:
        patch.setattr(training, "_shell", interrupt)
        assert factory(project, "final") == 1
    assert depths_in_the_final_test(project, "started") == [3, 2, 1]
    assert not depths_in_the_final_test(project)
    assert factory(project, "run") == 1
    change(project, "height/tries.toml", "[1, 2, 3, 4]", "[1]")
    assert factory(project, "final") == 0
    assert depths_in_the_final_test(project) == [3, 2, 1]
    assert depths_in_the_final_test(project, "started") == [3, 2, 1]


def test_final_refuses_to_split_linked_histories(project, trained, tmp_path_factory):
    path = project / "height" / experiment.RESULTS
    alias = tmp_path_factory.mktemp("history") / "alias"
    alias.hardlink_to(path)
    original = path.read_bytes()
    assert factory(project, "final") == 1
    assert path.samefile(alias) and path.read_bytes() == original


@pytest.mark.parametrize("part", ["run", "final", "compare"])
def test_shared_inode_in_nested_data_stops_evaluation(project, capsys, part):
    nested = project / "data/subfolder"
    nested.mkdir()
    (nested / "copy.csv").hardlink_to(project / "kept/test.csv")
    assert factory(project, part) == 1
    assert "isn't kept aside" in capsys.readouterr().err
    assert not (project / "height/results.jsonl").exists()


def test_explicit_files_cannot_be_hard_links_across_sets(project, capsys):
    change(project, "height/plan.toml", '["data"]', '["data/one.csv"]')
    data = project / "data/one.csv"
    data.unlink()
    data.hardlink_to(project / "kept/test.csv")
    assert factory(project, "plan") == 1
    assert "isn't kept aside" in capsys.readouterr().err


def test_equal_contents_in_separate_files_preserve_fingerprints(project):
    data = project / "data/one.csv"
    kept = project / "kept/test.csv"
    data.write_bytes(kept.read_bytes())
    plan = experiment.load_plan(project / "height")
    before = training.fingerprints(project, plan)
    data.unlink()
    data.write_bytes(kept.read_bytes())
    assert training.fingerprints(project, plan) == before


@pytest.mark.parametrize("remove", [False, True])
def test_changed_data_discards_last_training_score_and_counts_time(
    project, monkeypatch, capsys, remove
):
    change(project, "height/tries.toml", "[1, 2, 3, 4]", "[1]")
    original = training._do
    calls = 0

    def mutate(*args):
        nonlocal calls
        outcome = original(*args)
        calls += 1
        if calls == 2:
            path = project / "data/one.csv"
            if remove:
                path.unlink()
            else:
                path.write_text("changed")
        return outcome

    monkeypatch.setattr(training, "_do", mutate)
    assert factory(project, "run") == 1
    assert "data changed" in capsys.readouterr().err
    good, stale = results(project)
    assert good["status"] == "done"
    assert stale["status"] == "failed" and stale["seconds"] > 0
    assert stale["score"] is None and not stale["details"] and not stale["mistakes"]
    assert not (project / f"height/models/{stale['id']}-0-made-by.txt").exists()


@pytest.mark.parametrize("attempt", [1, 3])
def test_data_change_during_final_preserves_selection_and_retries_only_missing(
    project, trained, monkeypatch, capsys, attempt
):
    path = project / "kept/test.csv"
    before = path.read_bytes()
    original = training._do
    calls = 0

    def mutate(*args):
        nonlocal calls
        outcome = original(*args)
        calls += 1
        if calls == attempt:
            path.write_bytes(b"changed")
        return outcome

    with monkeypatch.context() as patch:
        patch.setattr(training, "_do", mutate)
        assert factory(project, "final") == 1
    assert "data changed" in capsys.readouterr().err
    assert calls == attempt
    assert depths_in_the_final_test(project) == [3, 2, 1][: attempt - 1]
    stale = results(project)[-1]
    assert stale["status"] == "failed" and stale["score"] is None
    path.write_bytes(before)
    assert factory(project, "run") == 1
    assert factory(project, "final") == 0
    assert depths_in_the_final_test(project) == [3, 2, 1]
    assert depths_in_the_final_test(project, "started") == [3, 2, 1]


def test_change_between_final_commands_stops_before_next_test(project, trained):
    steps = training.final(project / "height")
    next(steps)
    (project / "kept/test.csv").write_text("changed")
    with pytest.raises(experiment.ExperimentError, match="data changed"):
        next(steps)
    assert depths_in_the_final_test(project) == [3]


@pytest.mark.parametrize("target", ["current", "sibling"])
def test_model_change_during_final_stops_the_batch_and_allows_restore(
    project, trained, target, capsys
):
    originals = {
        path: path.read_bytes() for path in project.glob("height/models/*/model.txt")
    }
    command = (
        TEST
        + """
current = Path(os.environ["FACTORY_MODEL"])
for path in current.parent.glob("*/model.txt"):
    if (path.parent == current) == CHANGE_CURRENT:
        path.write_bytes(b"y" * path.stat().st_size)
"""
    )
    commit(
        project, "test.py", command.replace("CHANGE_CURRENT", str(target == "current"))
    )
    assert factory(project, "final") == 1
    assert "model" in capsys.readouterr().err
    assert depths_in_the_final_test(project, "started") == [3, 2, 1]
    if target == "current":
        last = results(project)[-1]
        assert last["status"] == "failed" and last["score"] is None
        assert not depths_in_the_final_test(project)
    else:
        assert depths_in_the_final_test(project) == [3]
        assert len([r for r in results(project) if r["kind"] == "test"]) == 4

    assert factory(project, "run") == 1
    for path, content in originals.items():
        path.write_bytes(content)
    commit(project, "test.py", TEST)
    assert factory(project, "final") == 0
    assert depths_in_the_final_test(project, "started") == [3, 2, 1]
    assert depths_in_the_final_test(project) == [3, 2, 1]
