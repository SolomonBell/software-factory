import os
import shutil

import pytest
from conftest import git, output, refusal

MISSING = "no-such-program"
SCHEDULE = """timezone = "UTC"
start = "02:00"
end = "07:00"
weekly_reset_day = "Monday"
weekly_reset_time = "09:00"
tasks_per_night = 2
unlimited_nights = 2
"""


@pytest.fixture
def ready(repo):
    """A project that is set up right."""
    set_test(repo, "true")
    git(repo, "add", "--all")
    git(repo, "commit", "--quiet", "-m", "Settings")
    git(repo, "push", "--quiet", "origin", "main")
    git(repo, "fetch", "--quiet", "origin")
    return repo


@pytest.fixture
def doctor(factory):
    """The ok lines and the error lines."""

    def run(folder, **env):
        result = factory("doctor", folder, **env)
        good = result.stdout.decode().splitlines()
        bad = result.stderr.decode().splitlines()
        assert all(line.startswith("ok:") for line in good), good
        assert all(line.startswith("error:") for line in bad), bad
        assert result.returncode == bool(bad)
        return good, bad

    return run


def set_test(root, command):
    text = f"[project]\nname = 'demo'\n[commands]\ntest = '''{command}'''\n"
    (root / "factory.toml").write_text(text)


def test_a_healthy_project(ready, factory, doctor):
    good, bad = doctor(ready)
    assert not bad
    assert len(good) >= 7
    assert len(output(factory("doctor", cwd=ready)).splitlines()) == len(good)


def test_the_repo_and_its_origin(ready, doctor):
    count = len(doctor(ready)[0])
    git(ready, "update-ref", "-d", "refs/remotes/origin/main")
    good, bad = doctor(ready)
    assert (len(good), len(bad)) == (count - 1, 1)
    assert "main" in bad[0]
    git(ready, "remote", "remove", "origin")
    good, bad = doctor(ready)
    assert (len(good), len(bad)) == (count - 2, 2)
    assert any("git remote add" in line for line in bad)
    (ready / "sub").mkdir()
    shutil.copy(ready / "factory.toml", ready / "sub")
    assert any("repo" in line for line in doctor(ready / "sub")[1])


def test_all_checks_run_in_an_empty_folder(ready, doctor, tmp_path):
    (tmp_path / "empty").mkdir()
    good, bad = doctor(tmp_path / "empty")
    assert bad
    assert len(good + bad) == len(doctor(ready)[0])


def test_all_checks_run_without_git(ready, doctor, tmp_path):
    (tmp_path / "bin").mkdir()
    count = len(doctor(ready)[0])
    good, bad = doctor(ready, PATH=str(tmp_path / "bin"))
    assert len(good + bad) == count
    assert any("git" in line and "install" in line for line in bad)


def test_the_settings(ready, doctor):
    (ready / "factory.toml").write_text("[project]\n")
    _, bad = doctor(ready)
    assert any("factory.toml" in line and "commands.test" in line for line in bad)
    (ready / "factory.toml").unlink()
    _, bad = doctor(ready)
    assert any("factory init" in line for line in bad)


@pytest.mark.parametrize("unset", ["user.name", "user.email"])
def test_name_and_email(ready, doctor, tmp_path, unset):
    git(ready, "config", "--unset", unset)
    env = {
        "HOME": str(tmp_path),
        "XDG_CONFIG_HOME": str(tmp_path),
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_SYSTEM": os.devnull,
    }
    (bad,) = doctor(ready, **env)[1]
    assert unset in bad


@pytest.mark.parametrize(
    "command",
    [
        MISSING,
        f"true && {MISSING}",
        f"true; {MISSING}",
        f"true\n{MISSING}",
        f"true # a comment\n{MISSING}",
        f"(true) || {MISSING}",
        f"true 2>&1 | {MISSING}",
        f"CI=1 {MISSING}",
        f"if true; then {MISSING}; fi",
        f"echo ';' x; {MISSING}",
        f"{MISSING} && . ./activate",
        "./missing.sh && true",
    ],
)
def test_a_missing_program(ready, doctor, command):
    set_test(ready, command)
    (bad,) = doctor(ready)[1]
    assert MISSING in bad or "missing.sh" in bad


def test_every_missing_program_is_named(ready, doctor):
    set_test(ready, "no-such-one && true && no-such-two")
    (bad,) = doctor(ready)[1]
    assert "no-such-one" in bad
    assert "no-such-two" in bad


@pytest.mark.parametrize(
    "command",
    [
        "CI=1 true",
        f"true > {MISSING} 2>&1",
        "true \\\n  --flag",
        f"true # && {MISSING}",
        f"true '{MISSING} && x'",
        f"true ';' {MISSING}",
        f"true '&&' {MISSING}",
        f'true "it\'s; {MISSING}"',
        "cd . && true",
        "test -d . && export A=1",
        f". venv/bin/activate && {MISSING}",
        "cd sub && ./run",
        "true t.c -o t && ./t",
        "$RUNNER && true",
    ],
)
def test_no_wrong_alarm(ready, doctor, command):
    set_test(ready, command)
    assert not doctor(ready)[1]


def test_a_script_must_be_there_and_run(ready, doctor):
    set_test(ready, "./run.sh")
    assert any("run.sh" in line for line in doctor(ready)[1])
    (ready / "run.sh").write_text("#!/bin/sh\n")
    (ready / "run.sh").chmod(0o644)
    assert any("run.sh" in line for line in doctor(ready)[1])
    (ready / "run.sh").chmod(0o755)
    assert not doctor(ready)[1]


def test_the_schedule(ready, doctor):
    assert any("schedule" in line for line in doctor(ready)[0])
    (ready / "schedule.toml").write_text(SCHEDULE)
    assert not doctor(ready)[1]
    (ready / "schedule.toml").write_text('timezone = "UTC"\n')
    (bad,) = doctor(ready)[1]
    assert "schedule.toml" in bad


def test_the_address_is_never_shown(ready, doctor):
    address = "https://me:" + "hunter2@example.com/x"
    git(ready, "remote", "set-url", "origin", address)
    good, bad = doctor(ready)
    assert "hunter2" not in "".join(good + bad)


def test_it_changes_nothing(ready, doctor):
    set_test(ready, "touch ran")
    before = {p: p.read_bytes() for p in ready.rglob("*") if p.is_file()}
    assert not doctor(ready)[1]
    assert before == {p: p.read_bytes() for p in ready.rglob("*") if p.is_file()}


def test_a_folder_that_is_not_there(factory, tmp_path):
    assert refusal(factory("doctor", tmp_path / "gone"))


def test_the_readme_shows_it(project):
    assert "factory doctor" in (project / "README.md").read_text()
