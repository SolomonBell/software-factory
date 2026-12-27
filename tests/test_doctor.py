import json
import os
from pathlib import Path

import pytest
from conftest import commit, copy_pushed, git, make_pushed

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
def project(copy_of, tmp_path):
    """A project that is set up right."""
    root = copy_pushed(copy_of, make_pushed, tmp_path)
    set_test(root, "true")
    return root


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
    assert (code, err, len(out)) == (0, [], 9)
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
    fix = 'factory install path/to/project --test "..."'
    assert fix in failure(capsys, project, "factory.toml")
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
    assert len(out + err) == 9


def test_all_checks_run_without_git(project, capsys, monkeypatch, tmp_path_factory):
    monkeypatch.setenv("PATH", str(tmp_path_factory.mktemp("empty")))
    code, out, err = examine(capsys, project)
    assert code == 1
    assert len(out + err) == 9
    assert sum("git is not installed; install git" in line for line in err) == 4


def snapshot(root):
    return {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}


def test_changes_nothing(project):
    commit(project, "tracked", "x\n")
    os.utime(project / "tracked", (0, 0))  # So that git status would rewrite it.
    set_test(project, "touch ran")
    before = snapshot(project)
    assert cli.main(["doctor", str(project)]) == 0
    assert snapshot(project) == before


def test_changes_nothing_when_files_were_not_pushed(installed):
    (installed / ".gitignore").write_text(".claude\n")
    before = snapshot(installed)
    assert cli.main(["doctor", str(installed)]) == 1
    assert snapshot(installed) == before


def install(root):
    assert cli.main(["install", str(root), "--test", "true"]) == 0


def push(root, *paths):
    git(root, "add", "--", *(paths or ["."]))
    git(root, "commit", "--quiet", "-m", "Change files")
    send(root)


def send(root):
    """The fixture's repo is on a branch called work, which goes to main."""
    git(root, "push", "--quiet", "origin", "HEAD:main")
    git(root, "fetch", "--quiet", "origin")


def installed_files(root):
    """The names in the list, and the list itself."""
    return sorted([*json.loads((root / LIST).read_text())["files"], LIST])


@pytest.fixture
def installed(project):
    """The factory is installed, but nothing of it is committed."""
    (project / "factory.toml").unlink()
    install(project)
    return project


def not_pushed(capsys, root):
    return failure(capsys, root, "factory files")


def test_files_that_were_not_committed(installed, capsys):
    names = installed_files(installed)
    line = not_pushed(capsys, installed)
    assert f": {len(names)} of the factory's files are not in origin/main" in line
    assert f": {', '.join(names[:3])} and {len(names) - 3} more; " in line
    assert names[3] not in line
    assert "commit them and push them to main" in line
    assert "git fetch origin" in line
    assert ".gitignore" not in line


def test_commit_without_push(installed, capsys):
    git(installed, "add", ".")
    git(installed, "commit", "--quiet", "-m", "Install")
    assert "commit them and push" in not_pushed(capsys, installed)
    send(installed)
    expected = "the factory's files are in origin/main, as last fetched"
    assert passing(installed, "factory files") == expected


def test_one_file_left_behind(installed, capsys):
    last = installed_files(installed)[-1]
    git(installed, "add", ".")
    git(installed, "reset", "--quiet", "--", last)
    git(installed, "commit", "--quiet", "-m", "Install")
    send(installed)
    line = not_pushed(capsys, installed)
    assert f": 1 of the factory's files are not in origin/main: {last}; " in line
    assert " more" not in line


def test_folder_that_gitignore_leaves_out(installed, capsys):
    (installed / ".gitignore").write_text(".claude\n")
    names = installed_files(installed)
    hidden = [name for name in names if name.startswith(".claude/")]
    line = not_pushed(capsys, installed)
    assert f".gitignore leaves out {len(hidden)} of them ({hidden[0]}, " in line
    assert "committing doesn't help" in line
    assert f'git check-ignore -v "{hidden[0]}"' in line
    assert f"{len(names)} of the factory's files" in line


def test_one_file_that_gitignore_leaves_out(installed, capsys):
    (installed / ".gitignore").write_text(f"/{LIST}\n")
    line = not_pushed(capsys, installed)
    assert f".gitignore leaves out 1 of them ({LIST}), so" in line
    assert f"{len(installed_files(installed))} of the factory's files" in line


def test_deleted_and_changed_files(installed):
    first, second = installed_files(installed)[:2]
    push(installed)
    (installed / first).unlink()
    passing(installed, "factory files")
    (installed / second).write_text("my own words\n")
    push(installed, second)
    passing(installed, "factory files")


def test_file_deleted_before_the_first_push(installed, capsys):
    names = installed_files(installed)
    (installed / names[0]).unlink()
    line = not_pushed(capsys, installed)
    assert f": {len(names) - 1} of the factory's files" in line
    assert names[0] not in line


def test_no_files_to_push_without_the_factory(project):
    assert "not installed" in passing(project, "factory files")


def test_no_origin_main_to_compare_with(online, capsys):
    install(online)
    assert "can't compare with origin/main" in not_pushed(capsys, online)


def test_no_git_to_compare_with(installed, capsys, monkeypatch, tmp_path_factory):
    monkeypatch.setenv("PATH", str(tmp_path_factory.mktemp("empty")))
    assert not_pushed(capsys, installed).endswith("git is not installed; install git")


@pytest.mark.parametrize(
    "text",
    [
        b"",
        b"[]",
        b"{}",
        b'{"files": []}',
        b"\xff",
        b"[" * 100_000,
        b'{"files": {"": ""}}',
        b'{"files": {".": ""}}',
        b'{"files": {"../x": ""}}',
        b'{"files": {"/x": ""}}',
        b'{"files": {"\\ud800": ""}}',
    ],
)
def test_damaged_list(installed, capsys, text):
    (installed / LIST).write_bytes(text)
    line = not_pushed(capsys, installed)
    assert line.endswith(f"{LIST} is damaged; restore it from git")


def test_folder_in_place_of_the_list(installed, capsys):
    (installed / LIST).unlink()
    (installed / LIST).mkdir()
    assert f"can't read {LIST}: " in not_pushed(capsys, installed)


def test_older_install_without_the_list(installed, capsys):
    (installed / LIST).unlink()
    assert f": {CHECKS}; commit" in not_pushed(capsys, installed)
    push(installed, CHECKS)
    text = passing(installed, "factory files")
    assert f"there is no {LIST}" in text and "factory install again" in text


def test_names_with_spaces(project, capsys):
    name = ".claude/skills/my skill/\u00e9 file.md"
    (project / name).parent.mkdir(parents=True)
    (project / name).write_text("x\n")
    # A name that is too long for a file doesn't exist, and is no reason to stop.
    (project / LIST).write_text(json.dumps({"files": {name: "", "x" * 300: ""}}))
    assert f": {LIST}, {name}; commit" in not_pushed(capsys, project)
    (project / ".gitignore").write_text("my skill/\n")
    line = not_pushed(capsys, project)
    assert f"leaves out 1 of them ({name}), so" in line
    (project / ".gitignore").unlink()
    push(project, LIST, name)
    passing(project, "factory files")


def test_github_is_not_contacted(installed):
    push(installed)
    git(installed, "remote", "set-url", "origin", str(installed / "gone"))
    passing(installed, "factory files")


def test_readme_shows_the_command():
    readme = (Path(__file__).parent.parent / "docs" / "commands.md").read_text()
    section = readme.split("## Connecting a project")[1].split("\n## ")[0]
    assert "factory doctor path/to/project" in section
    about = section.split("factory doctor path/to/project")[1]
    assert ".gitignore" in about and "origin/main" in about
