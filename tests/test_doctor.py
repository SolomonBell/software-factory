import os
from pathlib import Path

import pytest
from conftest import commit, git

from software_factory import cli, doctor

SCHEDULE = """
timezone = "UTC"
start = "22:00"
end = "06:00"
weekly_reset_day = "Monday"
weekly_reset_time = "09:00"
tasks_per_night = 3
unlimited_nights = 1
"""


def set_test(root, command, setup=None):
    lines = ["[project]", 'name = "demo"', "[commands]", f"test = '''{command}'''"]
    if setup:
        lines.append(f"setup = '{setup}'")
    (root / "factory.toml").write_text("\n".join(lines) + "\n")


@pytest.fixture
def project(online):
    """A project that is set up right."""
    git(online, "push", "--quiet", "origin", "main")
    git(online, "fetch", "--quiet", "origin")
    set_test(online, "true")
    return online


def examine(capsys, *args):
    code = cli.main(["doctor", *map(str, args)])
    out, err = capsys.readouterr()
    return code, out.splitlines(), err.splitlines()


def failure(capsys, root, label):
    """The one error line about this check."""
    code, _, err = examine(capsys, root)
    assert code == 1
    [line] = [line for line in err if line.startswith(f"error: {label}: ")]
    return line


def passing(root, label):
    [result] = [r for r in doctor.run(root) if r.label == label]
    assert result.passed, result.text
    return result.text


@pytest.mark.parametrize("given", [True, False])
def test_healthy_project(project, capsys, monkeypatch, given):
    monkeypatch.chdir(project)
    code, out, err = examine(capsys, *([project] if given else []))
    assert (code, err, len(out)) == (0, [], 8)
    assert all(line.startswith("ok: ") for line in out)


def test_missing_folder(tmp_path, capsys):
    code, out, err = examine(capsys, tmp_path / "gone")
    assert (code, out) == (1, [])
    assert err == [f"error: no folder at {tmp_path / 'gone'}"]


def test_not_a_repo(tmp_path, capsys):
    line = failure(capsys, tmp_path, "git repo")
    assert "git init" in line and "git says: fatal" in line


def test_subfolder_of_a_repo(project, capsys):
    (project / "sub").mkdir()
    assert "git init" in failure(capsys, project / "sub", "git repo")


def test_bare_repo(tmp_path, capsys):
    git(tmp_path, "init", "--quiet", "--bare")
    assert "git init" in failure(capsys, tmp_path, "git repo")


def test_no_origin(repo, capsys):
    line = failure(capsys, repo, "origin")
    assert "git remote add origin" in line


def test_address_is_never_shown(project, capsys):
    address = "https://me:" + "hunter2@example.com/x"
    git(project, "remote", "set-url", "origin", address)
    _, out, err = examine(capsys, project)
    assert "hunter2" not in "".join(out + err)


def test_no_main_branch(online, capsys):
    line = failure(capsys, online, "main branch")
    assert "git fetch origin main:refs/remotes/origin/main" in line
    assert "push one" in line


def test_no_settings(project, capsys):
    (project / "factory.toml").unlink()
    assert "factory init" in failure(capsys, project, "factory.toml")
    assert "fix factory.toml first" in failure(capsys, project, "test command")


def test_invalid_settings(project, capsys):
    (project / "factory.toml").write_text("[project]\n")
    line = failure(capsys, project, "factory.toml")
    assert "fix factory.toml: " in line
    assert "project.name" in line and "; commands.test" in line


def test_unreadable_settings(project, capsys):
    (project / "factory.toml").unlink()
    (project / "factory.toml").mkdir()
    assert "can't read" in failure(capsys, project, "factory.toml")


@pytest.mark.parametrize("unset", ["user.name", "user.email"])
def test_no_name_or_email(project, capsys, monkeypatch, unset):
    for name in list(os.environ):
        if name.startswith(("GIT_AUTHOR_", "GIT_COMMITTER_")):
            monkeypatch.delenv(name)
    for name in ("HOME", "XDG_CONFIG_HOME", "EMAIL"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_SYSTEM", os.devnull)
    git(project, "config", "--unset", unset)
    line = failure(capsys, project, "git name and email")
    assert f"git config --global {unset}" in line


@pytest.mark.parametrize(
    "command",
    [
        "no-such-program",
        "true && no-such-program",
        "true; no-such-program",
        "true\nno-such-program",
        "true # a comment\nno-such-program",
        "(true) || no-such-program",
        "true 2>&1 | no-such-program",
        "CI=1 no-such-program",
        "2>log no-such-program",
        "if true; then no-such-program; fi",
        "no-such-program && . ./activate",
        "true '' && no-such-program",
        "echo ';' x; no-such-program",
        "echo '<<' x && no-such-program",
        "echo \\> && no-such-program",
        "echo a#b && no-such-program",
        "true # a comment \\\nno-such-program",
        "no-such-program <<END\nx\nEND",
        "no-such-program && check() { true; }",
        "true && no-such-program",
        "true t.c -o t && ./t && no-such-program",
    ],
)
def test_missing_program(project, capsys, command):
    set_test(project, command)
    line = failure(capsys, project, "test command")
    assert "can't find no-such-program; install" in line


@pytest.mark.parametrize(
    "command",
    [
        "CI=1 true",
        "true > no-such-file 2>&1",
        "true \\\n  --flag",
        "true # && no-such-program",
        "cd . && true",
        "true 'no-such-program && x'",
        'true -m "" no-such-program',
        "test '' = ''",
        "true ';' no-such-program",
        "true -d '|' -f 1",
        "true \\; no-such-program",
        "true '>' x '&&' no-such-program",
        'true "it\'s; no-such-program"',
    ],
)
def test_programs_that_are_there(project, command):
    set_test(project, command)
    assert passing(project, "test command") == "no program is missing"


@pytest.mark.parametrize(
    "command",
    [
        ". venv/bin/activate && no-such-program",
        "source venv/bin/activate && no-such-program",
        "export A=1; no-such-program",
        "eval x && no-such-program",
        "PATH=bin no-such-program",
        "$RUNNER && no-such-program",
        "`which x` && no-such-program",
        "~/bin/x && no-such-program",
        "cat <<END\nno-such-program\nEND",
        "cd sub && ./run",
        "true t.c -o t && ./t",
        "if [ -x ./gradlew ]; then ./gradlew test; else true; fi",
        "check() { true; }; check",
        "check () { true; }; check",
        "function check { true; }; check",
        "alias foo=true; foo",
        "names=(foo bar); true",
        "[[ a < b && c ]]",
        "(( 1 + 2 )) && true",
        'true "$(echo "a; no-such-program")"',
        "true $(no-such-program)",
        "true $'it\\'s; no-such-program'",
        "diff <(no-such-program) x",
    ],
)
def test_what_cannot_be_checked(project, command):
    set_test(project, command)
    assert "can't be checked without running it" in passing(project, "test command")


def test_every_missing_program_and_the_setup_command(project, capsys):
    set_test(project, "no-such-one && no-such-two", setup="make tools")
    line = failure(capsys, project, "test command")
    assert "no-such-one, no-such-two" in line
    assert "setup command (make tools)" in line


def test_script_in_the_project(project, capsys, monkeypatch):
    set_test(project, "./run.sh")
    monkeypatch.chdir(project.parent)
    assert "./run.sh" in failure(capsys, project.name, "test command")
    script = project / "run.sh"
    script.write_text("#!/bin/sh\n")
    script.chmod(0o644)
    assert "./run.sh" in failure(capsys, project.name, "test command")
    script.chmod(0o755)
    passing(Path(project.name), "test command")


@pytest.mark.parametrize("command", ["./run.sh && true", "CI=1 ./run.sh; ./run.sh"])
def test_missing_script_that_comes_first(project, capsys, command):
    set_test(project, command)
    line = failure(capsys, project, "test command")
    assert "can't find ./run.sh; install what is missing" in line
    assert "can't be checked" not in line


def test_unclosed_quote(project, capsys):
    set_test(project, "true 'oops")
    assert "fix commands.test" in failure(capsys, project, "test command")


def test_no_schedule_is_fine(project):
    assert "nothing runs on a schedule" in passing(project, "schedule")


def test_valid_schedule(project):
    (project / "schedule.toml").write_text(SCHEDULE)
    assert passing(project, "schedule") == "schedule.toml is valid"


def test_invalid_schedule(project, capsys):
    (project / "schedule.toml").write_text('timezone = "UTC"\n')
    line = failure(capsys, project, "schedule")
    assert "fix schedule.toml: " in line and "start is required" in line


LIST = ".claude/factory-files.json"
CHECKS = ".github/workflows/factory.yml"
OTHERS = '"**/CLAUDE.md", "**/.mcp.json"'


def set_rules(root, *patterns, marker=LIST):
    """A project where the factory is installed, with these protected paths."""
    set_test(root, "true")
    if patterns:
        listed = ", ".join(f"'{pattern}'" for pattern in patterns)
        with (root / "factory.toml").open("a") as file:
            file.write(f"[rules]\nprotected_paths = [{listed}]\n")
    (root / marker).parent.mkdir(parents=True, exist_ok=True)
    (root / marker).write_text("\n")


@pytest.mark.parametrize(
    ("patterns", "missing"),
    [
        ((), f'".claude/**", {OTHERS}, "schedule.toml"'),
        (("factory.toml", ".github/**"), f'".claude/**", {OTHERS}, "schedule.toml"'),
        ((".claude/**", "**/CLAUDE.md", "**/.mcp.json"), '"schedule.toml"'),
        (("schedule.toml",), f'".claude/**", {OTHERS}'),
        ((".claude/*", "schedule.toml"), f'".claude/**", {OTHERS}'),
        ((".claude/agents/**", "schedule.toml"), f'".claude/**", {OTHERS}'),
        ((".claude/**", "CLAUDE.md", ".mcp.json", "schedule.toml"), OTHERS),
    ],
)
def test_unprotected_rules(project, capsys, patterns, missing):
    set_rules(project, *patterns)
    assert failure(capsys, project, "protected files") == (
        "error: protected files: agents may change the factory's rules; "
        f"add {missing} to protected_paths in factory.toml"
    )


@pytest.mark.parametrize(
    "patterns",
    [
        (".claude/**", "**/CLAUDE.md", "**/.mcp.json", "schedule.toml"),
        (".cl*/**", "**/CLAUDE.md", "**/.mcp.json", "*.toml"),
        ("**",),
    ],
)
def test_protected_rules(project, patterns):
    set_rules(project, *patterns)
    expected = "the agents' instructions and the schedule are protected"
    assert passing(project, "protected files") == expected


@pytest.mark.parametrize("marker", [LIST, CHECKS])
def test_one_factory_file_means_installed(project, capsys, marker):
    set_rules(project, marker=marker)
    failure(capsys, project, "protected files")


def test_nothing_to_protect_without_the_factory(project):
    (project / "factory.toml").write_text("[project]\n")
    assert "not installed" in passing(project, "protected files")


def test_protection_needs_valid_settings(project, capsys):
    set_rules(project)
    (project / "factory.toml").write_text("[project]\n")
    line = failure(capsys, project, "protected files")
    assert line.endswith("fix factory.toml first")


def test_a_new_install_is_protected(repo):
    assert cli.main(["install", str(repo), "--test", "true"]) == 0
    assert "are protected" in passing(repo, "protected files")


def test_all_checks_run_in_an_empty_folder(tmp_path, capsys):
    code, out, err = examine(capsys, tmp_path)
    assert code == 1
    assert len(out + err) == 8


def test_all_checks_run_without_git(project, capsys, monkeypatch, tmp_path_factory):
    monkeypatch.setenv("PATH", str(tmp_path_factory.mktemp("empty")))
    code, out, err = examine(capsys, project)
    assert code == 1
    assert len(out + err) == 8
    assert sum("git is not installed; install git" in line for line in err) == 4


def test_changes_nothing(project):
    commit(project, "tracked", "x\n")
    os.utime(project / "tracked", (0, 0))  # So that git status would rewrite it.
    set_test(project, "touch ran")

    def snapshot():
        return {p: p.read_bytes() for p in project.rglob("*") if p.is_file()}

    before = snapshot()
    assert cli.main(["doctor", str(project)]) == 0
    assert snapshot() == before


def test_readme_shows_the_command():
    readme = (Path(__file__).parent.parent / "docs" / "commands.md").read_text()
    section = readme.split("## Connecting a project")[1].split("\n## ")[0]
    assert "factory doctor path/to/project" in section
