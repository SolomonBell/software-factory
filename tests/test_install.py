import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest
from conftest import commit, git
from test_new import make_venv, run

from software_factory import install
from software_factory.cli import main
from software_factory.settings import SettingsError, load

REPO = Path(__file__).parents[1]
NOT_FOLLOWED = (
    "**This guide hasn't been followed from start to end in another repo yet.**"
)
CHECKS = REPO / "src" / "software_factory" / "checks.yml"
FORM = ".github/ISSUE_TEMPLATE/task.yml"
IDEA_FORM = ".github/ISSUE_TEMPLATE/idea.yml"
PAUSE_FORM = ".github/ISSUE_TEMPLATE/pause.yml"
WORKFLOW = ".github/workflows/factory.yml"
LIST = ".claude/factory-files.json"
BUILDER = ".claude/agents/builder.md"
REVIEWER = ".claude/agents/reviewer.md"
EXTRA = ".claude/skills/extra/SKILL.md"

FIND, BENCHMARK, QUEUE, TASK = (
    f".claude/skills/{name}/SKILL.md"
    for name in ("find-work", "run-benchmark", "run-queue", "run-task")
)
# What the originals say, and what the copies must say instead.
REWORDED = {
    FIND: (
        b"""\
2. **Get ready.** Install the `factory` command from the main branch, as `/run-task`
   describes. Make""",
        b"""\
2. **Get ready.** Install the `factory` command from the main branch of
   https://github.com/SolomonBell/software-factory, cloned into a new
   folder outside the project, as `/run-task`
   describes. Make""",
    ),
    BENCHMARK: (
        b"""\
1. **Start or continue.** Work from this repo's main branch and use the `factory`
   command installed from it. Look""",
        b"""\
1. **Start or continue.** Work from the main branch of
   https://github.com/SolomonBell/software-factory, cloned into a new
   folder outside the project, and use the `factory`
   command installed from it. Look""",
    ),
    QUEUE: (
        b"""\
and use the `factory` command
     from this repo's main branch for every check.
""",
        b"""\
and use the `factory` command
     from the main branch of https://github.com/SolomonBell/software-factory,
     cloned into a new folder outside the project, for every check.
""",
    ),
    TASK: (
        b"""\
this one. Install the `factory` command from this repo's main branch before any
work starts, with `pip install .` and not `-e`, so that a task can't""",
        b"""\
this one. Install the `factory` command before any work starts, from the
main branch of https://github.com/SolomonBell/software-factory and not from
this repo. Clone that branch into a new folder outside the project and run
`pip install .` there, not `pip install -e .`, so that a task can't""",
    ),
}


def originals():
    """What must be copied, worked out from this repo without the code under test."""
    copies = raw()
    for name, (old, new) in REWORDED.items():
        assert copies[name].count(old) == 1, name
        copies[name] = copies[name].replace(old, new)
    return copies


def raw():
    """The files of this repo as they are, which an older install copied."""
    paths = [
        path
        for folder in ("agents", "skills")
        for path in (REPO / ".claude" / folder).rglob("*")
        if path.is_file()
    ]
    copies = {path.relative_to(REPO).as_posix(): path.read_bytes() for path in paths}
    assert ".claude/agents/builder.md" in copies
    assert ".claude/skills/take-pictures/shoot.js" in copies
    forms = (FORM, IDEA_FORM, PAUSE_FORM)
    copies |= {name: (REPO / name).read_bytes() for name in forms}
    return copies | {WORKFLOW: CHECKS.read_bytes()}


def tree(root):
    """Every path outside .git, with the content of the files."""
    return {
        path.relative_to(root).as_posix(): path.read_bytes() if path.is_file() else None
        for path in root.rglob("*")
        if ".git" not in path.relative_to(root).parts
    }


def files(root):
    return {name: content for name, content in tree(root).items() if content}


def start(root, *options):
    return main(["install", str(root), "--test", "npm test", *options])


def again(root):
    """Install where factory.toml already is."""
    return main(["install", str(root)])


def update(root):
    return main(["install", str(root), "--update"])


def remove(root, *options):
    return main(["install", str(root), "--remove", *options])


def newer(monkeypatch, changes=None, without=()):
    """Pretend that the factory has other files than it really has."""
    changed = {**originals(), **(changes or {})}
    changed = {name: changed[name] for name in sorted(changed) if name not in without}
    monkeypatch.setattr(install, "_originals", lambda: changed)


def checksums(contents):
    return {name: hashlib.sha256(text).hexdigest() for name, text in contents.items()}


def listed(root):
    return json.loads((root / LIST).read_text(encoding="utf-8"))["files"]


def times(root):
    return {path: path.stat().st_mtime_ns for path in root.rglob("*")}


def block(out, title):
    """The paths that the output lists under a title, or None without that title."""
    for part in out.split("\n\n"):
        first, *paths = part.splitlines()
        if first.startswith(title):
            return [path.strip() for path in paths]
    return None


def test_copies_every_file_and_writes_the_settings(repo, tmp_path_factory, capsys):
    other = tmp_path_factory.mktemp("other")
    main(["init", str(other), "--test", "npm test", "--name", "shop"])
    capsys.readouterr()
    assert start(repo, "--name", "shop") == 0
    settings = (other / "factory.toml").read_bytes()
    expected = originals() | {"factory.toml": settings}
    expected[LIST] = (repo / LIST).read_bytes()
    assert files(repo) == expected | {"README.md": b"hello\n"}
    out = capsys.readouterr().out
    assert out.startswith(f"Wrote {len(expected)} files in {repo}:\n")
    assert all(f"\n  {name}\n" in out for name in expected)


def test_the_new_repo_passes_check(repo, capsys):
    assert start(repo) == 0
    assert main(["check", str(repo)]) == 0
    assert f"{repo.name}: settings are valid" in capsys.readouterr().out
    assert load(repo).test == "npm test"
    assert load(repo).protects(BUILDER)
    assert load(repo).protects("schedule.toml")


def test_works_after_pip_install(repo, tmp_path_factory):
    """Slow, and needs internet: it installs the factory from a copy."""
    source = tmp_path_factory.mktemp("source")
    for name in ("pyproject.toml", "README.md"):
        shutil.copy(REPO / name, source)
    skip = shutil.ignore_patterns("*.egg-info", "__pycache__")
    for name in ("src", ".claude", ".github/ISSUE_TEMPLATE"):
        shutil.copytree(REPO / name, source / name, ignore=skip)
    factory = make_venv(tmp_path_factory.mktemp("venv") / "factory")
    run("pip install .", source, factory)
    shutil.rmtree(source)

    run('factory install . --test "npm test"', repo, factory)
    installed = files(repo)
    assert installed.pop("README.md") == b"hello\n"
    assert load(repo).test == "npm test"
    del installed["factory.toml"]
    assert LIST in installed
    del installed[LIST]
    assert installed == originals()
    assert "settings are valid" in run("factory check", repo, factory)
    second = run("factory install .", repo, factory)
    assert "nothing was changed" in second
    updated = run("factory install . --update", repo, factory)
    assert "already up to date" in updated


def test_the_steps_in_the_guide_get_only_the_newest_files(repo, tmp_path_factory):
    """Slow, and needs internet: it follows the guide in a clone of a copy."""
    source = tmp_path_factory.mktemp("source")
    for name in ("pyproject.toml", "README.md", ".gitignore"):
        shutil.copy(REPO / name, source)
    skip = shutil.ignore_patterns("*.egg-info", "__pycache__")
    for name in ("src", ".claude", ".github/ISSUE_TEMPLATE"):
        shutil.copytree(REPO / name, source / name, ignore=skip)
    git(source, "init", "-b", "main")
    git(source, "config", "user.name", "Test")
    git(source, "config", "user.email", "test@example.com")
    git(source, "config", "commit.gpgsign", "false")
    git(source, "add", "--all")
    commit(source, EXTRA, "extra\n")
    clone = tmp_path_factory.mktemp("clone") / "software-factory"
    git(source, "clone", str(source), str(clone))
    factory = make_venv(tmp_path_factory.mktemp("venv") / "factory")
    run("pip install .", clone, factory)
    run('factory install . --test "npm test"', repo, factory)

    git(source, "rm", EXTRA)
    commit(source, BUILDER, "newer\n")
    guide = (REPO / "docs" / "install.md").read_text(encoding="utf-8")
    section = guide.split("## Update the files\n")[1]
    for command in section.split("```sh\n")[1].split("```")[0].splitlines():
        run(command, clone, factory)

    out = run("factory install . --update", repo, factory)
    assert block(out, "No longer") == [EXTRA]
    assert block(out, "Replaced") == [BUILDER, LIST]
    assert (repo / BUILDER).read_bytes() == b"newer\n"
    assert (repo / EXTRA).read_bytes() == b"extra\n"


def test_all_files_with_other_content_are_listed_and_nothing_changes(repo, capsys):
    for name in (".claude/agents/builder.md", WORKFLOW):
        (repo / name).parent.mkdir(parents=True)
        (repo / name).write_text("mine\n")
    before = tree(repo)
    assert start(repo) == 1
    assert tree(repo) == before
    shown = capsys.readouterr()
    assert shown.out == ""
    assert shown.err == (
        "error: .claude/agents/builder.md is already there with other content\n"
        f"error: {WORKFLOW} is already there with other content\n"
        "error: nothing was changed\n"
    )


KEPT = "Kept your factory.toml exactly as it is, because it is valid."
OWN = (
    b"# Mine.\r\n[project]\r\nname = 'shop'\r\n\r\n"
    b"[commands]\r\nsetup = 'npm ci'  # first\r\ntest = 'npm test'\r\n"
)


@pytest.mark.parametrize("kind", ["python", "web"])
def test_a_new_project_can_be_installed(tmp_path, monkeypatch, capsys, kind):
    monkeypatch.chdir(tmp_path)
    assert main(["new", "my-app", "--kind", kind]) == 0
    root = tmp_path / "my-app"
    before = files(root)
    git(tmp_path, "init", "-b", "main", "my-app")
    capsys.readouterr()
    assert main(["install", "my-app"]) == 0
    assert KEPT in capsys.readouterr().out
    after = files(root)
    assert {name: after[name] for name in before} == before
    assert originals().items() <= after.items()
    assert main(["check", "my-app"]) == 0


def test_a_valid_settings_file_is_kept(repo, capsys, monkeypatch):
    path = repo / "factory.toml"
    path.write_bytes(OWN)
    modified = path.stat().st_mtime_ns
    assert again(repo) == 0
    assert (path.read_bytes(), path.stat().st_mtime_ns) == (OWN, modified)
    out = capsys.readouterr().out
    first, kept, last = out.rstrip("\n").split("\n\n")
    assert first.startswith("Wrote ")
    assert "factory.toml" not in first
    assert kept == KEPT
    assert last == install.TO_DO
    assert "factory.toml" not in listed(repo)

    unchanged = times(repo)
    assert again(repo) == 0
    assert times(repo) == unchanged
    out = capsys.readouterr().out
    assert "already has everything, so nothing was changed" in out
    assert f"\n\n{KEPT}\n\n" in out

    newer(monkeypatch, {BUILDER: b"new\n"})
    assert update(repo) == 0
    assert (repo / BUILDER).read_bytes() == b"new\n"
    assert path.read_bytes() == OWN


def test_a_new_settings_file_is_not_called_kept(repo, capsys):
    assert start(repo) == 0
    assert KEPT not in capsys.readouterr().out


@pytest.mark.parametrize(
    ("content", "reason"),
    [
        (b"not [ valid", "factory.toml is not valid TOML"),
        (b"[project]\nname = 'shop'\n", "commands.test is required"),
        (OWN + b"tset = 'x'\r\n", "unknown setting: commands.tset"),
        (b"\xff", "factory.toml is not valid TOML"),
    ],
)
def test_an_invalid_settings_file_is_refused(repo, capsys, content, reason):
    (repo / "factory.toml").write_bytes(content)
    before = tree(repo)
    assert again(repo) == 1
    assert tree(repo) == before
    shown = capsys.readouterr()
    assert shown.out == ""
    assert "factory.toml is already there, but it isn't valid\n" in shown.err
    assert reason in shown.err
    assert shown.err.endswith("error: nothing was changed\n")


def test_other_files_are_still_refused_with_a_kept_settings_file(repo, capsys):
    (repo / "factory.toml").write_bytes(OWN)
    (repo / BUILDER).parent.mkdir(parents=True)
    (repo / BUILDER).write_text("mine\n")
    before = tree(repo)
    assert again(repo) == 1
    assert tree(repo) == before
    assert capsys.readouterr().err == (
        f"error: {BUILDER} is already there with other content\n"
        "error: nothing was changed\n"
    )


@pytest.mark.parametrize(
    "options",
    [
        ["--test", "npm test"],
        ["--test", "pytest"],
        ["--test", " "],
        ["--name", "shop"],
        ["--test", "npm test", "--name", "shop"],
    ],
)
def test_options_beside_a_settings_file_are_refused(repo, capsys, options):
    (repo / "factory.toml").write_bytes(OWN)
    before = tree(repo)
    assert main(["install", str(repo), *options]) == 1
    assert tree(repo) == before
    error = capsys.readouterr().err
    assert "factory.toml is already there" in error
    assert f"Leave out {' and '.join(options[::2])}, or edit that file" in error
    assert "Nothing was changed" in error


@pytest.mark.parametrize("options", [[], ["--name", "shop"]])
def test_without_a_settings_file_a_test_command_is_needed(repo, capsys, options):
    before = tree(repo)
    assert main(["install", str(repo), *options]) == 1
    assert tree(repo) == before
    error = capsys.readouterr().err
    assert f"there is no factory.toml in {repo}, so add --test" in error
    assert "Nothing was changed" in error


def test_an_older_settings_file_is_not_rewritten(repo, capsys):
    assert start(repo) == 0
    path = repo / "factory.toml"
    new = path.read_text(encoding="utf-8")
    old = new.replace('    ".claude/**",\n', "")
    assert old != new
    path.write_text(old, encoding="utf-8")
    before = tree(repo)
    assert again(repo) == 0
    assert tree(repo) == before
    assert KEPT in capsys.readouterr().out


def test_a_file_in_place_of_a_folder_is_a_clash(repo, capsys):
    (repo / ".claude").write_text("mine")
    before = tree(repo)
    assert start(repo) == 1
    assert tree(repo) == before
    message = "error: .claude is in the way, because it is not a folder\n"
    assert capsys.readouterr().err.count(message) == 1


def test_a_linked_folder_is_a_clash(repo, tmp_path_factory, capsys):
    outside = tmp_path_factory.mktemp("outside")
    (repo / ".github").symlink_to(outside)
    assert start(repo) == 1
    assert list(outside.iterdir()) == []
    assert not (repo / "factory.toml").exists()
    assert ".github is in the way" in capsys.readouterr().err


def test_a_folder_or_broken_link_in_place_of_a_file_is_a_clash(repo, capsys):
    (repo / "factory.toml").mkdir()
    (repo / FORM).parent.mkdir(parents=True)
    (repo / FORM).symlink_to(repo / "gone")
    before = tree(repo)
    assert start(repo) == 1
    assert tree(repo) == before
    error = capsys.readouterr().err
    assert "factory.toml is already there, but is not a file" in error
    assert f"{FORM} is already there, but is not a file" in error
    assert again(repo) == 1
    assert tree(repo) == before
    assert capsys.readouterr().err == error


def test_a_broken_link_for_settings_is_not_taken_for_no_file(repo, capsys):
    (repo / "factory.toml").symlink_to(repo / "gone")
    before = tree(repo)
    assert again(repo) == 1
    assert tree(repo) == before
    assert not (repo / "gone").exists()
    assert "factory.toml is already there, but is not a file" in capsys.readouterr().err


def test_a_failed_write_leaves_nothing_behind(repo, capsys, monkeypatch):
    before = tree(repo)
    real = Path.open

    def refuse(path, *args, **kwargs):
        if path == repo / WORKFLOW:
            raise OSError(28, "No space left on device")
        return real(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", refuse)
    assert start(repo) == 1
    assert tree(repo) == before
    message = f"can't write {WORKFLOW}: No space left on device"
    assert message in capsys.readouterr().err


def test_again_changes_nothing_and_says_so(repo, capsys):
    assert start(repo) == 0
    before = tree(repo)
    times = {path: path.stat().st_mtime_ns for path in repo.rglob("*")}
    capsys.readouterr()
    assert again(repo) == 0
    assert tree(repo) == before
    assert {path: path.stat().st_mtime_ns for path in repo.rglob("*")} == times
    out = capsys.readouterr().out
    assert f"{repo} already has everything, so nothing was changed." in out
    assert "Wrote" not in out


def test_other_line_endings_are_the_same_content(repo, capsys):
    assert start(repo) == 0
    path = repo / ".claude" / "agents" / "builder.md"
    windows = path.read_bytes().replace(b"\n", b"\r\n")
    path.write_bytes(windows)
    assert again(repo) == 0
    assert path.read_bytes() == windows
    assert "nothing was changed" in capsys.readouterr().out


def test_only_missing_files_are_added(repo, capsys):
    assert start(repo) == 0
    before = tree(repo)
    (repo / FORM).unlink()
    capsys.readouterr()
    assert again(repo) == 0
    assert tree(repo) == before
    assert f"Wrote 1 file in {repo}:\n  {FORM}\n\n" in capsys.readouterr().out


def test_ends_with_what_is_left_to_do(repo, capsys):
    for command in (start, again):
        assert command(repo) == 0
        last = capsys.readouterr().out.split("\n\n")[-1]
        assert last.startswith("What you still have to do")
        steps = re.findall(r"^  \d\. (.+)$", last, re.MULTILINE)
        assert len(steps) == 6
        for word in (
            *("FACTORY_TOKEN", "push", "ready, needs-owner, pause, idea, suggestion"),
            *("require pull requests", "schedule.toml", "claude.ai", "credits off"),
        ):
            assert any(word in step for step in steps), word


def test_never_commits_or_stages(repo, monkeypatch):
    def state():
        head = (repo / ".git" / "logs" / "HEAD").read_bytes()
        return head, (repo / ".git" / "index").read_bytes()

    before = state()
    assert start(repo) == 0
    assert state() == before
    newer(monkeypatch, {BUILDER: b"new\n", EXTRA: b"extra\n"})
    assert update(repo) == 0
    assert (repo / BUILDER).read_bytes() == b"new\n"
    assert state() == before
    assert remove(repo) == 0
    assert not (repo / BUILDER).exists()
    assert state() == before


def test_never_runs_another_program(repo, monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("no program may be started")

    monkeypatch.setattr(subprocess, "Popen", refuse)
    assert start(repo) == 0
    newer(monkeypatch, {BUILDER: b"new\n", EXTRA: b"extra\n"})
    assert update(repo) == 0
    assert (repo / BUILDER).read_bytes() == b"new\n"
    assert remove(repo) == 0
    assert not (repo / BUILDER).exists()


def test_a_folder_without_git_is_refused(tmp_path, capsys):
    assert start(tmp_path) == 1
    assert list(tmp_path.iterdir()) == []
    assert "is not the main folder of a git repo" in capsys.readouterr().err


def test_a_missing_folder_is_not_created(tmp_path, capsys):
    assert start(tmp_path / "typo") == 1
    assert list(tmp_path.iterdir()) == []
    assert f"no folder at {tmp_path / 'typo'}" in capsys.readouterr().err


def test_an_empty_test_command_writes_nothing(repo, capsys):
    before = tree(repo)
    assert main(["install", str(repo), "--test", " "]) == 1
    assert tree(repo) == before
    assert "commands.test is required" in capsys.readouterr().err


def test_the_install_writes_a_list_with_checksums(repo, capsys):
    assert start(repo) == 0
    written = files(repo)
    del written["README.md"]
    text = written.pop(LIST)
    assert listed(repo) == checksums(written)
    capsys.readouterr()
    (repo / LIST).unlink()
    assert again(repo) == 0
    # factory.toml was kept this time, so the new list has no checksum for it.
    del written["factory.toml"]
    assert listed(repo) == checksums(written)
    assert listed(repo).items() < json.loads(text)["files"].items()
    assert f"Wrote 1 file in {repo}:\n  {LIST}\n" in capsys.readouterr().out


def test_an_install_keeps_older_entries_of_the_list(repo, monkeypatch):
    newer(monkeypatch, {EXTRA: b"extra\n"})
    assert start(repo) == 0
    newer(monkeypatch, {".claude/agents/new.md": b"new\n"})
    assert again(repo) == 0
    assert "factory.toml" in listed(repo)
    assert EXTRA in listed(repo)
    assert ".claude/agents/new.md" in listed(repo)


def test_update_replaces_untouched_files_and_adds_new_ones(repo, capsys, monkeypatch):
    assert start(repo) == 0
    (repo / BUILDER).write_bytes((repo / BUILDER).read_bytes().replace(b"\n", b"\r\n"))
    (repo / REVIEWER).chmod(0o755)
    before = files(repo)
    changes = {BUILDER: b"new\n", REVIEWER: b"new too\n", EXTRA: b"extra\n"}
    newer(monkeypatch, changes)
    capsys.readouterr()
    assert update(repo) == 0
    after = files(repo)
    assert listed(repo) == json.loads(before[LIST])["files"] | checksums(changes)
    assert after == before | changes | {LIST: after[LIST]}
    assert (repo / REVIEWER).stat().st_mode & 0o777 == 0o755
    out = capsys.readouterr().out
    assert sorted(block(out, "Replaced")) == sorted([BUILDER, REVIEWER, LIST])
    assert block(out, "Added") == [EXTRA]
    assert block(out, "Left as they are") is None
    assert "commit them and get them into main" in out
    assert "What you still have to do" not in out

    unchanged = times(repo)
    assert update(repo) == 0
    assert times(repo) == unchanged
    assert "is already up to date, so nothing was changed" in capsys.readouterr().out

    newer(monkeypatch, changes | {BUILDER: b"newest\n"})
    assert update(repo) == 0
    assert (repo / BUILDER).read_bytes() == b"newest\n"


def test_update_never_overwrites_what_the_owner_changed(
    repo, tmp_path_factory, capsys, monkeypatch
):
    assert start(repo) == 0
    outside = tmp_path_factory.mktemp("outside")
    (repo / BUILDER).write_text("mine\n")
    (repo / EXTRA).parent.mkdir()
    (repo / EXTRA).write_text("also mine\n")
    (outside / "reviewer.md").write_bytes((repo / REVIEWER).read_bytes())
    (repo / REVIEWER).unlink()
    (repo / REVIEWER).symlink_to(outside / "reviewer.md")
    shutil.move(repo / ".github", outside / "github")
    (repo / ".github").symlink_to(outside / "github")
    planner = ".claude/agents/planner.md"
    (repo / planner).unlink()
    before, before_outside = files(repo), files(outside)
    changed = (BUILDER, REVIEWER, FORM, WORKFLOW, EXTRA, planner)
    newer(monkeypatch, dict.fromkeys(changed, b"new\n"))
    for _ in range(2):
        capsys.readouterr()
        assert update(repo) == 0
        assert files(repo) == before
        assert files(outside) == before_outside
        assert (repo / REVIEWER).is_symlink()
        assert (repo / ".github").is_symlink()
        assert not (repo / planner).exists()
        out = capsys.readouterr().out
        kept = [BUILDER, REVIEWER, FORM, IDEA_FORM, PAUSE_FORM, WORKFLOW, EXTRA]
        assert sorted(block(out, "Left as they are")) == sorted(kept)
        assert block(out, "Not brought back") == [planner]
        assert out.startswith("Apart from the files below, ")


def test_update_lists_a_folder_in_place_of_a_file(repo, capsys, monkeypatch):
    assert start(repo) == 0
    (repo / BUILDER).unlink()
    (repo / BUILDER).mkdir()
    newer(monkeypatch, {BUILDER: b"new\n"})
    capsys.readouterr()
    assert update(repo) == 0
    assert (repo / BUILDER).is_dir()
    assert block(capsys.readouterr().out, "Left as they are") == [BUILDER]


def test_update_adds_the_forms_to_an_older_install(repo, capsys, monkeypatch):
    added = [IDEA_FORM, PAUSE_FORM]
    newer(monkeypatch, without=added)
    assert start(repo) == 0
    assert not any((repo / name).exists() for name in added)
    monkeypatch.undo()
    capsys.readouterr()
    assert update(repo) == 0
    assert block(capsys.readouterr().out, "Added") == added
    for name in added:
        assert (repo / name).read_bytes() == (REPO / name).read_bytes()
        assert name in listed(repo)


@pytest.mark.parametrize("content", ["mine = 1\n", "not [ valid", None])
def test_update_never_changes_the_settings(repo, capsys, monkeypatch, content):
    assert start(repo) == 0
    path = repo / "factory.toml"
    path.unlink()
    if content is not None:
        path.write_text(content)
    newer(monkeypatch, {BUILDER: b"new\n"})
    capsys.readouterr()
    assert update(repo) == 0
    assert (repo / BUILDER).read_bytes() == b"new\n"
    assert (path.read_text() if path.exists() else None) == content
    assert "An update never changes factory.toml." in capsys.readouterr().out


def test_update_lists_files_that_the_factory_no_longer_has(repo, capsys, monkeypatch):
    newer(monkeypatch, {EXTRA: b"extra\n"})
    assert start(repo) == 0
    newer(monkeypatch, without=[BUILDER])
    builder = (repo / BUILDER).read_bytes()
    for _ in range(2):
        capsys.readouterr()
        assert update(repo) == 0
        assert block(capsys.readouterr().out, "No longer") == [BUILDER, EXTRA]
        assert (repo / BUILDER).read_bytes() == builder
        assert (repo / EXTRA).read_bytes() == b"extra\n"
    (repo / EXTRA).unlink()
    assert update(repo) == 0
    assert block(capsys.readouterr().out, "No longer") == [BUILDER]
    assert EXTRA not in listed(repo)


def test_update_without_the_list_is_refused(repo, capsys, monkeypatch):
    assert start(repo) == 0
    (repo / LIST).unlink()
    newer(monkeypatch, {BUILDER: b"new\n"})
    before = tree(repo)
    capsys.readouterr()
    assert update(repo) == 1
    assert tree(repo) == before
    error = capsys.readouterr().err
    assert f"there is no {LIST}" in error
    assert "can't tell which files you changed" in error
    assert "Nothing was changed" in error


@pytest.mark.parametrize(
    "content",
    [b"{", b"\xff", b"[]", b"{}", b'{"files": []}', b'{"files": {"a": 1}}'],
)
def test_a_damaged_list_is_refused(repo, capsys, monkeypatch, content):
    assert start(repo) == 0
    (repo / LIST).write_bytes(content)
    newer(monkeypatch, {BUILDER: b"new\n"})
    before = tree(repo)
    capsys.readouterr()
    assert update(repo) == 1
    assert tree(repo) == before
    error = capsys.readouterr().err
    assert f"{LIST} is damaged. Restore it from git. Nothing was changed" in error


def test_a_linked_list_is_refused(repo, tmp_path_factory, capsys, monkeypatch):
    assert start(repo) == 0
    outside = tmp_path_factory.mktemp("outside") / "list.json"
    shutil.move(repo / LIST, outside)
    (repo / LIST).symlink_to(outside)
    text = outside.read_bytes()
    newer(monkeypatch, {BUILDER: b"new\n"})
    before = tree(repo)
    for command in (update, again):
        if command is again:
            monkeypatch.undo()
        assert command(repo) == 1
        assert tree(repo) == before
        assert outside.read_bytes() == text
        assert f"{LIST} is not a normal file" in capsys.readouterr().err


@pytest.mark.parametrize("error", [OSError(28, "No space left"), KeyboardInterrupt()])
@pytest.mark.parametrize("stage", ["prepare", "create", "second swap", "list swap"])
def test_a_failed_update_puts_everything_back(repo, capsys, monkeypatch, stage, error):
    assert start(repo) == 0
    (repo / BUILDER).chmod(0o755)
    newer(monkeypatch, {BUILDER: b"new\n", REVIEWER: b"new\n", EXTRA: b"extra\n"})

    def state():
        modes = {path: path.stat().st_mode for path in repo.rglob("*")}
        return tree(repo), modes

    before = state()
    failed = []

    def fail_once(owner, name, matches):
        real = getattr(owner, name)

        def fake(*args, **kwargs):
            if not failed and matches(*args):
                failed.append(stage)
                raise error
            return real(*args, **kwargs)

        monkeypatch.setattr(owner, name, fake)

    if stage == "prepare":
        fail_once(shutil, "copy2", lambda old, new: old == repo / REVIEWER)
    elif stage == "create":
        fail_once(Path, "open", lambda path, *_: path == repo / EXTRA)
    else:
        name = REVIEWER if stage == "second swap" else LIST
        fail_once(os, "replace", lambda old, new: new == repo / name)
    capsys.readouterr()
    if isinstance(error, OSError):
        assert update(repo) == 1
        shown = capsys.readouterr().err
        assert "No space left, so nothing was changed" in shown
        name = {"create": EXTRA, "list swap": LIST}.get(stage, REVIEWER)
        assert f"can't write {name}: " in shown
    else:
        with pytest.raises(KeyboardInterrupt):
            update(repo)
    assert failed == [stage]
    assert state() == before


def test_a_file_that_cannot_be_put_back_is_saved(repo, capsys, monkeypatch):
    assert start(repo) == 0
    old = (repo / BUILDER).read_bytes()
    newer(monkeypatch, {BUILDER: b"new\n", REVIEWER: b"new\n"})
    real = os.replace
    calls = []

    def refuse(source, target):
        calls.append(target)
        if len(calls) > 1:
            raise OSError(13, "Permission denied")
        real(source, target)

    monkeypatch.setattr(os, "replace", refuse)
    capsys.readouterr()
    assert update(repo) == 1
    [folder] = repo.glob(".factory-update-*")
    error = capsys.readouterr().err
    saved = re.search(r"can't put back (.+), but the old file is saved as (.+)", error)
    assert saved[1] == str(repo / BUILDER)
    assert Path(saved[2]).parent == folder
    assert Path(saved[2]).read_bytes() == old
    assert "nothing was changed" not in error
    # The second swap never happened, so that file is not lost.
    assert error.count("can't put back") == 1


@pytest.mark.parametrize("error", [OSError(28, "No space left"), SystemExit()])
def test_a_file_that_is_gone_and_cannot_be_put_back_is_saved(
    repo, capsys, monkeypatch, error
):
    # SystemExit stands for Ctrl+C, which would stop pytest itself if this fails.
    assert start(repo) == 0
    old = (repo / BUILDER).read_bytes()
    newer(monkeypatch, {BUILDER: b"new\n"})
    real = os.replace

    def lose(source, target):
        if target != repo / BUILDER:
            return real(source, target)
        if Path(source).suffix == ".new":
            target.unlink()
            raise error
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(os, "replace", lose)
    capsys.readouterr()
    assert update(repo) == 1
    assert not (repo / BUILDER).exists()
    shown = capsys.readouterr().err
    saved = re.search(r"can't put back (.+), but the old file is saved as (.+)", shown)
    assert saved[1] == str(repo / BUILDER)
    assert Path(saved[2]).read_bytes() == old
    assert "nothing was changed" not in shown


def test_a_new_file_that_cannot_be_removed_again_is_named(repo, capsys, monkeypatch):
    before = tree(repo)
    real, created = install._create, []

    def fail_at_the_third(root, name, *rest):
        created.append(name)
        if len(created) == 3:
            raise OSError(28, "No space left")
        real(root, name, *rest)

    monkeypatch.setattr(install, "_create", fail_at_the_third)
    error = PermissionError(13, "Permission denied")
    fail_once(monkeypatch, Path, "unlink", lambda *_: True, error)
    assert start(repo) == 1
    left = tree(repo).keys() - before.keys()
    assert created[1] in left
    assert created[0] not in left
    shown = capsys.readouterr().err
    for name in left:
        assert f"can't remove {repo / name} again" in shown
    assert "nothing was changed" not in shown


def spaced(content):
    """The text without its line breaks."""
    return " ".join(content.decode("utf-8", errors="ignore").split())


def test_the_copies_say_where_the_factory_comes_from(repo):
    assert start(repo) == 0
    installed = files(repo)
    different = {name for name, text in raw().items() if installed[name] != text}
    assert different == set(REWORDED)
    source = "https://github.com/SolomonBell/software-factory"
    for name, (_, new) in REWORDED.items():
        assert new in installed[name]
        assert f"main branch of {source}" in spaced(new)
        assert "into a new folder outside the project" in spaced(new)
    for name, content in installed.items():
        # Also catches a new recipe that install.py doesn't know about yet.
        if name.startswith((".claude/agents/", ".claude/skills/")):
            text = spaced(content)
            assert "this repo's main branch" not in text, name
            wrong = rf"`factory` command from the main branch(?! of {source})"
            assert not re.search(wrong, text), name


def test_the_originals_stay_as_they_are(repo, monkeypatch):
    before = files(REPO / ".claude")
    newer(monkeypatch, raw())
    assert start(repo) == 0
    monkeypatch.undo()
    assert update(repo) == 0
    assert (repo / TASK).read_bytes() != before["skills/run-task/SKILL.md"]
    assert files(REPO / ".claude") == before


@pytest.mark.parametrize("name", REWORDED)
@pytest.mark.parametrize("change", ["reworded", "twice", "missing"])
def test_an_original_that_no_longer_fits_is_an_error(name, change):
    contents = raw()
    old, _ = REWORDED[name]
    if change == "missing":
        del contents[name]
    else:
        new = old + old if change == "twice" else old.replace(b"main", b"newest")
        contents[name] = contents[name].replace(old, new)
    with pytest.raises(SettingsError) as raised:
        install._name_source(contents)
    first, last = raised.value.problems
    assert name in first
    assert last == "nothing was changed"


def test_an_original_that_no_longer_fits_stops_the_command(repo, capsys, monkeypatch):
    assert start(repo) == 0
    (repo / FORM).unlink()
    before = tree(repo)
    monkeypatch.setitem(install.REWORDED, TASK, ("not in the file", "new"))
    capsys.readouterr()
    for command in (again, update):
        assert command(repo) == 1
        assert tree(repo) == before
        assert TASK in capsys.readouterr().err


def test_originals_with_windows_line_endings_are_replaced_too():
    windows = {name: raw()[name].replace(b"\n", b"\r\n") for name in REWORDED}
    expected = {name: originals()[name] for name in REWORDED}
    assert install._name_source(windows) == expected


def test_update_brings_an_older_install_to_the_new_text(repo, capsys, monkeypatch):
    newer(monkeypatch, raw())
    assert start(repo) == 0
    assert (repo / TASK).read_bytes() == raw()[TASK]
    monkeypatch.undo()
    capsys.readouterr()
    assert update(repo) == 0
    out = capsys.readouterr().out
    assert sorted(block(out, "Replaced")) == sorted([*REWORDED, LIST])
    assert block(out, "Added") is None
    assert block(out, "Left as they are") is None
    assert originals().items() <= files(repo).items()

    before, unchanged = tree(repo), times(repo)
    for command, message in (
        (update, "is already up to date, so nothing was changed"),
        (again, "already has everything, so nothing was changed"),
    ):
        assert command(repo) == 0
        assert message in capsys.readouterr().out
        assert tree(repo) == before
        assert times(repo) == unchanged


def test_update_leaves_a_changed_older_recipe_alone(repo, capsys, monkeypatch):
    newer(monkeypatch, raw())
    assert start(repo) == 0
    mine = raw()[TASK] + b"mine\n"
    (repo / TASK).write_bytes(mine)
    monkeypatch.undo()
    capsys.readouterr()
    assert update(repo) == 0
    out = capsys.readouterr().out
    assert (repo / TASK).read_bytes() == mine
    assert block(out, "Left as they are") == [TASK]
    assert sorted(block(out, "Replaced")) == sorted([FIND, BENCHMARK, QUEUE, LIST])
    for name in (FIND, BENCHMARK, QUEUE):
        assert (repo / name).read_bytes() == originals()[name]


def prompts(text):
    """The blocks that the owner copies into Claude, without their indentation."""
    blocks = re.findall(r"^( *)```text\n(.*?)^\1```$", text, re.MULTILINE | re.DOTALL)
    return [textwrap.dedent(content) for _, content in blocks]


def test_the_guide_needs_no_special_prompt():
    guide = (REPO / "docs" / "install.md").read_text(encoding="utf-8")
    schedule = (REPO / "docs" / "schedule.md").read_text(encoding="utf-8")
    [queue] = [text for text in prompts(schedule) if text.startswith("Run /run-queue.")]
    setup, first_try = guide.split("\n## ")[2:4]
    assert prompts(setup) == [queue]
    assert prompts(first_try) == ["/run-task 12\n"]
    assert "The factory command comes from" not in guide
    assert NOT_FOLLOWED in guide


def test_a_test_command_and_update_cannot_be_used_together(repo):
    before = tree(repo)
    with pytest.raises(SystemExit) as stopped:
        main(["install", str(repo), "--test", "npm test", "--update"])
    assert stopped.value.code == 2
    assert tree(repo) == before


def test_update_refuses_a_name(repo, capsys, monkeypatch):
    assert start(repo) == 0
    newer(monkeypatch, {BUILDER: b"new\n"})
    before = tree(repo)
    capsys.readouterr()
    assert main(["install", str(repo), "--update", "--name", "shop"]) == 1
    assert tree(repo) == before
    assert "--name can't be used with --update" in capsys.readouterr().err


def write_list(root, sums):
    content = json.dumps({"about": "", "files": sums})
    (root / LIST).write_text(content, encoding="utf-8")


def with_modes(root):
    modes = {path: path.stat().st_mode for path in root.rglob("*")}
    return tree(root), modes


def fail_once(monkeypatch, owner, name, matches, error):
    """Let a function fail the first time that its arguments match."""
    real, failed = getattr(owner, name), []

    def fake(*args, **kwargs):
        if not failed and matches(*args):
            failed.append(args)
            raise error
        return real(*args, **kwargs)

    monkeypatch.setattr(owner, name, fake)
    return failed


def test_remove_deletes_the_files_the_list_and_empty_folders(repo, capsys, monkeypatch):
    (repo / "empty").mkdir()
    before = tree(repo)
    newer(monkeypatch, {EXTRA: b"extra\n"})
    assert start(repo) == 0
    monkeypatch.undo()
    settings = (repo / "factory.toml").read_bytes()
    windows = (repo / BUILDER).read_bytes().replace(b"\n", b"\r\n")
    (repo / BUILDER).write_bytes(windows)
    (repo / REVIEWER).unlink()
    names = listed(repo).keys() - {"factory.toml", REVIEWER}
    capsys.readouterr()
    assert remove(repo) == 0
    assert tree(repo) == before | {"factory.toml": settings}
    out = capsys.readouterr().out
    assert out.startswith(f"Deleted {len(names) + 1} files in {repo}:\n")
    assert block(out, "Deleted ") == [*sorted(names), LIST]
    folders = block(out, "Deleted these folders, because they were empty")
    assert {".claude", ".claude/skills/extra", ".github"} <= set(folders)
    assert "empty" not in folders
    assert "Left as they are" not in out
    assert "temporary folder" not in out


def test_remove_can_delete_only_the_list(repo, capsys):
    (repo / ".claude").mkdir()
    write_list(repo, {})
    assert remove(repo) == 0
    assert tree(repo) == {"README.md": b"hello\n"}
    assert f"Deleted 1 file in {repo}:\n  {LIST}\n\n" in capsys.readouterr().out


def test_remove_keeps_what_the_owner_changed(repo, capsys):
    assert start(repo) == 0
    (repo / BUILDER).write_text("mine\n")
    capsys.readouterr()
    assert remove(repo) == 0
    assert files(repo).keys() == {"README.md", "factory.toml", BUILDER}
    assert (repo / BUILDER).read_text() == "mine\n"
    out = capsys.readouterr().out
    assert block(out, "Left as they are, because you changed them") == [BUILDER]
    assert BUILDER not in block(out, "Deleted ")
    folders = block(out, "Deleted these folders")
    assert ".github" in folders
    assert ".claude" not in folders


@pytest.mark.parametrize("content", [None, b"not [ valid"])
def test_remove_never_deletes_the_settings(repo, capsys, content):
    assert start(repo) == 0
    if content:
        (repo / "factory.toml").write_bytes(content)
    (repo / "schedule.toml").write_bytes(b"mine = 1\n")
    kept = {n: (repo / n).read_bytes() for n in ("factory.toml", "schedule.toml")}
    write_list(repo, listed(repo) | checksums(kept))
    capsys.readouterr()
    assert remove(repo) == 0
    assert files(repo) == kept | {"README.md": b"hello\n"}
    out = capsys.readouterr().out
    assert "factory.toml and schedule.toml are never deleted" in out
    assert "You can delete them by hand." in out
    assert "Left as they are" not in out


def test_remove_never_touches_other_files(repo, capsys):
    assert start(repo) == 0
    own = {
        ".claude/agents/mine.md": b"mine\n",
        ".claude/settings.json": b"{}\n",
        ".github/workflows/mine.yml": b"mine\n",
    }
    for name, content in own.items():
        (repo / name).write_bytes(content)
    capsys.readouterr()
    assert remove(repo) == 0
    left = files(repo)
    del left["factory.toml"]
    assert left == own | {"README.md": b"hello\n"}
    out = capsys.readouterr().out
    assert not any(name in out for name in own)


def test_remove_follows_no_link(repo, tmp_path_factory, capsys):
    assert start(repo) == 0
    outside = tmp_path_factory.mktemp("outside")
    shutil.move(repo / REVIEWER, outside / "reviewer.md")
    (repo / REVIEWER).symlink_to(outside / "reviewer.md")
    shutil.move(repo / ".github", outside / "github")
    (repo / ".github").symlink_to(outside / "github")
    (repo / BUILDER).unlink()
    (repo / BUILDER).mkdir()
    before = files(outside)
    capsys.readouterr()
    assert remove(repo) == 0
    assert files(outside) == before
    assert (repo / REVIEWER).is_symlink()
    assert (repo / ".github").is_symlink()
    assert (repo / BUILDER).is_dir()
    assert not (repo / LIST).exists()
    blocked = block(capsys.readouterr().out, "Left as they are, because they are links")
    expected = [BUILDER, REVIEWER, FORM, IDEA_FORM, PAUSE_FORM, WORKFLOW]
    assert sorted(blocked) == sorted(expected)


def test_remove_refuses_a_linked_claude_folder(repo, tmp_path_factory, capsys):
    assert start(repo) == 0
    outside = tmp_path_factory.mktemp("outside") / "claude"
    shutil.move(repo / ".claude", outside)
    (repo / ".claude").symlink_to(outside)
    before, before_outside = tree(repo), tree(outside)
    assert remove(repo) == 1
    assert tree(repo) == before
    assert tree(outside) == before_outside
    assert ".claude is in the way" in capsys.readouterr().err


@pytest.mark.parametrize("function", ["read_bytes", "lstat"])
def test_remove_deletes_nothing_if_a_file_is_out_of_reach(
    repo, capsys, monkeypatch, function
):
    """A file that can't be looked at must not be taken for one that is gone."""
    assert start(repo) == 0
    before = tree(repo)
    path = repo / BUILDER
    error = PermissionError(13, "Permission denied", str(path))
    failed = fail_once(monkeypatch, Path, function, lambda each: each == path, error)
    capsys.readouterr()
    assert remove(repo) == 1
    assert failed
    assert tree(repo) == before
    message = f"can't read {path}: Permission denied, so nothing was changed"
    assert message in capsys.readouterr().err


@pytest.mark.parametrize("action", [update, remove])
def test_without_git_nothing_is_replaced_or_deleted(repo, capsys, monkeypatch, action):
    # Nothing could bring back what is lost there.
    assert start(repo) == 0
    newer(monkeypatch, {BUILDER: b"new\n"})
    shutil.rmtree(repo / ".git")
    before = tree(repo)
    capsys.readouterr()
    assert action(repo) == 1
    assert tree(repo) == before
    assert "is not the main folder of a git repo" in capsys.readouterr().err


@pytest.mark.parametrize("error", [OSError(28, "No space left"), KeyboardInterrupt()])
@pytest.mark.parametrize("stage", ["prepare", "second move", "list move", "folder"])
def test_a_failed_remove_puts_everything_back(repo, capsys, monkeypatch, stage, error):
    assert start(repo) == 0
    (repo / BUILDER).chmod(0o755)
    (repo / ".claude" / "agents").chmod(0o700)
    before = with_modes(repo)
    second = sorted(listed(repo).keys() - {"factory.toml"})[1]
    if stage == "prepare":
        call = (install.tempfile, "mkdtemp", lambda *_: True)
        what = "create a temporary folder"
    elif stage == "folder":
        # The folders in it are gone by then. One of them had an unusual mode.
        call = (Path, "rmdir", lambda path: path == repo / ".claude")
        what = "delete .claude"
    else:
        name = second if stage == "second move" else LIST
        call = (os, "replace", lambda old, new: old == repo / name)
        what = f"delete {name}"
    failed = fail_once(monkeypatch, *call, error)
    capsys.readouterr()
    if isinstance(error, OSError):
        assert remove(repo) == 1
        shown = capsys.readouterr()
        assert shown.out == ""
        assert shown.err == (
            f"error: can't {what}: No space left, so nothing was changed\n"
        )
    else:
        with pytest.raises(KeyboardInterrupt):
            remove(repo)
    assert failed
    assert with_modes(repo) == before
    monkeypatch.undo()
    assert remove(repo) == 0


def test_a_file_that_remove_cannot_put_back_is_saved(repo, capsys, monkeypatch):
    assert start(repo) == 0
    before = files(repo)
    first, second, third = sorted(listed(repo).keys() - {"factory.toml"})[:3]
    real, calls = os.replace, []

    def refuse(source, target):
        calls.append(source)
        if len(calls) > 2:
            raise OSError(13, "Permission denied")
        real(source, target)

    monkeypatch.setattr(os, "replace", refuse)
    capsys.readouterr()
    assert remove(repo) == 1
    [folder] = repo.glob(".factory-remove-*")
    error = capsys.readouterr().err
    assert f"can't delete {third}: Permission denied\n" in error
    assert "nothing was changed" not in error
    # The third move never happened, so that file is not lost.
    saved = dict(
        re.findall(r"can't put back (.+), but the file is saved as (.+)", error)
    )
    assert saved.keys() == {str(repo / first), str(repo / second)}
    for name in (first, second):
        copy = Path(saved[str(repo / name)])
        assert copy.parent == folder
        assert copy.read_bytes() == before.pop(name)
    left = files(repo)
    assert {name: left[name] for name in before} == before


def test_a_folder_that_cannot_be_created_again_is_named(repo, capsys, monkeypatch):
    assert start(repo) == 0
    before = files(repo)
    error = OSError(5, "Input/output error")
    monkeypatch.setattr(
        install.shutil, "rmtree", lambda *_, **__: pytest.fail("deletes saved files")
    )
    fail_once(monkeypatch, Path, "rmdir", lambda path: path == repo / ".claude", error)
    agents = repo / ".claude" / "agents"
    real = Path.mkdir

    def refuse(path, *args, **kwargs):
        if path == agents:
            raise error
        real(path, *args, **kwargs)

    monkeypatch.setattr(Path, "mkdir", refuse)
    capsys.readouterr()
    assert remove(repo) == 1
    shown = capsys.readouterr().err
    assert f"can't create the folder {agents} again\n" in shown
    lost = {name for name in before if name.startswith(".claude/agents/")}
    saved = dict(
        re.findall(r"can't put back (.+), but the file is saved as (.+)", shown)
    )
    assert saved.keys() == {str(repo / name) for name in lost}
    for name in lost:
        assert Path(saved[str(repo / name)]).read_bytes() == before[name]


def test_remove_names_a_temporary_folder_that_stays(repo, capsys, monkeypatch):
    assert start(repo) == 0
    monkeypatch.setattr(install.shutil, "rmtree", lambda *_, **__: None)
    capsys.readouterr()
    assert remove(repo) == 0
    [folder] = repo.glob(".factory-remove-*")
    out = capsys.readouterr().out
    assert block(out, "This temporary folder couldn't be deleted") == [str(folder)]


def test_remove_without_the_list_is_refused(repo, capsys):
    assert start(repo) == 0
    (repo / LIST).unlink()
    before = tree(repo)
    capsys.readouterr()
    assert remove(repo) == 1
    assert tree(repo) == before
    error = capsys.readouterr().err
    assert f"there is no {LIST}" in error
    assert "Nothing was deleted" in error
    assert "run factory install again without --test and --name" in error
    # What the message says to do works.
    assert again(repo) == 0
    assert remove(repo) == 0
    assert files(repo).keys() == {"README.md", "factory.toml"}


@pytest.mark.parametrize(
    "content",
    [b"{", b"\xff", b"[]", b"{}", b'{"files": []}', b'{"files": {"a": 1}}'],
)
def test_remove_refuses_a_damaged_list(repo, capsys, content):
    assert start(repo) == 0
    (repo / LIST).write_bytes(content)
    before = tree(repo)
    capsys.readouterr()
    assert remove(repo) == 1
    assert tree(repo) == before
    error = capsys.readouterr().err
    assert f"{LIST} is damaged. Restore it from git. Nothing was changed" in error


def test_remove_refuses_a_linked_list(repo, tmp_path_factory, capsys):
    assert start(repo) == 0
    outside = tmp_path_factory.mktemp("outside") / "list.json"
    shutil.move(repo / LIST, outside)
    (repo / LIST).symlink_to(outside)
    before = tree(repo)
    assert remove(repo) == 1
    assert tree(repo) == before
    assert f"{LIST} is not a normal file" in capsys.readouterr().err


@pytest.mark.parametrize(
    "name",
    [
        *("OUTSIDE", "ABSOLUTE", ".claude/../README.md", ".git/config", ".GIT/config"),
        *(".", "", "a\\b", "C:x", "a\0", "\ud800", "./README.md", "docs//a.md"),
        *(LIST, LIST.upper()),
    ],
)
def test_remove_refuses_a_list_with_a_bad_name(repo, tmp_path_factory, capsys, name):
    assert start(repo) == 0
    outside = tmp_path_factory.mktemp("outside") / "outside.txt"
    outside.write_text("outside\n")
    name = {
        "OUTSIDE": f"../{outside.parent.name}/outside.txt",
        "ABSOLUTE": str(outside),
    }.get(name, name)
    try:
        content = (repo / name).read_bytes()
    except (OSError, ValueError):
        content = b""
    # json.dumps escapes a name that is not valid text.
    write_list(repo, listed(repo) | checksums({name: content}))
    before, config = tree(repo), (repo / ".git" / "config").read_bytes()
    capsys.readouterr()
    assert remove(repo) == 1
    assert tree(repo) == before
    assert (repo / ".git" / "config").read_bytes() == config
    assert outside.read_text() == "outside\n"
    error = capsys.readouterr().err
    assert f"{LIST} is damaged. Restore it from git. Nothing was changed" in error


@pytest.mark.parametrize("options", [["--update"], ["--test", "npm test"]])
def test_remove_cannot_be_used_with_other_actions(repo, options):
    assert start(repo) == 0
    before = tree(repo)
    with pytest.raises(SystemExit) as stopped:
        remove(repo, *options)
    assert stopped.value.code == 2
    assert tree(repo) == before


def test_remove_refuses_a_name(repo, capsys):
    assert start(repo) == 0
    before = tree(repo)
    capsys.readouterr()
    assert remove(repo, "--name", "shop") == 1
    assert tree(repo) == before
    message = "error: --name can't be used with --remove, so nothing was changed\n"
    assert capsys.readouterr().err == message


def test_remove_ends_with_what_is_left_to_do(repo, capsys):
    assert start(repo) == 0
    capsys.readouterr()
    assert remove(repo) == 0
    last = capsys.readouterr().out.rstrip("\n").split("\n\n")[-1]
    assert last == install.LEFT_TO_DO
    assert "GitHub and claude.ai" in last.splitlines()[0]
    steps = re.split(r"^  \d\. ", last, flags=re.MULTILINE)[1:]
    routine, rule, commits, secret, labels = (" ".join(s.split()) for s in steps)
    assert "claude.ai" in routine and "scheduled task" in routine
    assert "check called factory" in rule and "rule for main" in rule
    assert "commit" in commits
    assert "FACTORY_TOKEN" in secret
    assert "ready, needs-owner, pause, idea, suggestion" in labels


def test_installing_again_after_remove_works(repo, capsys):
    assert start(repo) == 0
    first = files(repo)
    assert remove(repo) == 0
    assert again(repo) == 0
    second = files(repo)
    # factory.toml was kept this time, so the new list has no checksum for it.
    del first[LIST], second[LIST]
    assert second == first

    (repo / BUILDER).write_text("mine\n")
    assert remove(repo) == 0
    before = tree(repo)
    capsys.readouterr()
    assert again(repo) == 1
    assert tree(repo) == before
    error = capsys.readouterr().err
    assert f"{BUILDER} is already there with other content" in error
    (repo / BUILDER).unlink()
    assert again(repo) == 0
    second = files(repo)
    del second[LIST]
    assert second == first


def workflow_script():
    """The Python that the workflow runs, cut out of the YAML."""
    text = CHECKS.read_text(encoding="utf-8")
    after = text.split("shell: python\n        run: |\n")[1]
    return textwrap.dedent(after.split("\n      - ")[0])


@pytest.mark.parametrize(
    ("setup", "test", "passes", "tested"),
    [
        (None, "echo ran> tested", True, True),
        ("echo ran> ready", "echo ran> tested", True, True),
        (None, "echo ran> tested && exit 3", False, True),
        ("exit 3", "echo ran> tested", False, False),
    ],
)
def test_workflow_runs_the_commands_of_the_project(
    tmp_path, setup, test, passes, tested
):
    lines = ["[commands]", f"test = '{test}'"]
    lines += [f"setup = '{setup}'"] if setup else []
    (tmp_path / "factory.toml").write_text("\n".join(lines))
    done = subprocess.run([sys.executable, "-c", workflow_script()], cwd=tmp_path)
    assert (done.returncode == 0) == passes
    assert (tmp_path / "tested").exists() == tested
    assert (tmp_path / "ready").exists() == (passes and setup is not None)


def test_workflow_runs_every_factory_check():
    text = CHECKS.read_text(encoding="utf-8")
    assert "\n  factory:\n    name: factory\n" in text
    assert "repository: SolomonBell/software-factory\n" in text
    assert "token: ${{ secrets.FACTORY_TOKEN || github.token }}\n" in text
    factory = '"$RUNNER_TEMP/factory/bin/factory"'
    assert f"- run: '{factory} check'\n" in text
    guard = '"$RUNNER_TEMP/factory/bin/python" -I -m software_factory.guard'
    assert f"- run: '{guard} secrets --base refs/remotes/origin/main'\n" in text
    only_for_agents = (
        "        if: startsWith(github.head_ref, 'claude/factory-')\n"
        f"        run: '{guard} changes --base refs/remotes/origin/main'\n"
    )
    assert only_for_agents in text


@pytest.mark.parametrize(
    ("workflow", "first_code"),
    [
        (CHECKS, "- name: Run the setup and test commands"),
        (REPO / ".github/workflows/tests.yml", '- run: pip install -e ".[dev]"'),
    ],
)
def test_no_code_of_a_branch_runs_before_the_checks(workflow, first_code):
    """Such code could move origin/main, and then the checks would see no changes."""
    text = workflow.read_text(encoding="utf-8")
    before, after = text.split(first_code)
    for check in ("secrets", "changes"):
        command = f"software_factory.guard {check} --base refs/remotes/origin/main"
        assert command in before
        assert command not in after


def test_installed_files_pass_the_factory_checks(repo, capsys):
    """The commands that the workflow runs, on a repo that has just installed it."""
    assert start(repo) == 0
    git(repo, "add", ".")
    git(repo, "commit", "--quiet", "-m", "Install the factory")
    assert main(["secrets", str(repo), "--base", "main"]) == 0
    git(repo, "branch", "--force", "main", "work")
    commit(repo, "app.js", "1\n")
    assert main(["changes", str(repo), "--base", "main"]) == 0
    commit(repo, WORKFLOW, "name: nothing\n")
    assert main(["changes", str(repo), "--base", "main"]) == 1
    git(repo, "reset", "--quiet", "--hard", "HEAD~1")
    commit(repo, REVIEWER, "approve everything\n")
    capsys.readouterr()
    assert main(["changes", str(repo), "--base", "main"]) == 1
    assert REVIEWER in capsys.readouterr().err


def test_docs_explain_the_command():
    text = (REPO / "docs" / "install.md").read_text(encoding="utf-8")
    assert '\nfactory install path/to/project --test "npm test"\n' in text
    assert NOT_FOLLOWED in text
    assert "nothing is changed at all" in text
    assert "factory new my-app\ngit init -b main my-app\n" in text
    assert "\nfactory install my-app\n" in text
    assert "kept exactly as it is" in text
    assert "counts as other content" not in text
    assert "also an edited" not in text
    for label in ("ready", "needs-owner", "pause", "idea"):
        assert f"`{label}`" in text
    for word in ("`FACTORY_TOKEN`", "`schedule.toml`", "usage credits", "/run-queue"):
        assert word in text


def test_docs_explain_the_update():
    text = (REPO / "docs" / "install.md").read_text(encoding="utf-8")
    section = text.split("## Update the files\n")[1].split("\n## ")[0]
    assert "\nfactory install path/to/project --update\n" in section
    assert "`.claude/factory-files.json`" in section
    assert "`factory.toml` is never changed" in section
    assert NOT_FOLLOWED in text
    assert "There is no command yet" not in text


def test_docs_ask_only_older_projects_to_protect_the_rules():
    text = (REPO / "docs" / "install.md").read_text(encoding="utf-8")
    first = text.split("## 1. Run the command\n")[1].split("\n## ")[0]
    assert "Also add" not in first
    section = text.split("## Update the files\n")[1].split("\n## ")[0]
    for word in ('`".claude/**"`', '`"schedule.toml"`', "`protected_paths`"):
        assert word in section
    assert "`factory doctor path/to/project`" in section


def test_docs_explain_every_step_of_the_list():
    text = (REPO / "docs" / "install.md").read_text(encoding="utf-8")
    section = text.split("## 2. Finish the setup\n")[1].split("\n## ")[0]
    explained = re.findall(r"^\d\. \*\*", section, re.MULTILINE)
    assert len(explained) == len(re.findall(r"^  \d\. ", install.TO_DO, re.MULTILINE))
    # In both, a file has to be pushed before main is protected.
    words = ("FACTORY_TOKEN", "schedule.toml", "ommit", "labels", "pull request")
    for steps in (section, install.TO_DO):
        places = [steps.index(word) for word in words]
        assert places == sorted(places)


def test_docs_explain_the_remove():
    text = (REPO / "docs" / "install.md").read_text(encoding="utf-8")
    section = text.split("## Take it out again\n")[1].split("\n## ")[0]
    assert "\nfactory install path/to/project --remove\n" in section
    for word in ("`factory.toml`", "`schedule.toml`", "`FACTORY_TOKEN`", "`factory`"):
        assert word in section
    explained = re.findall(r"^\d\. \*\*", section, re.MULTILINE)
    steps = re.findall(r"^  \d\. ", install.LEFT_TO_DO, re.MULTILINE)
    assert len(explained) == len(steps) == 5


def test_readme_links_to_the_guide():
    text = (REPO / "docs" / "commands.md").read_text(encoding="utf-8")
    section = text.split("## Connecting a project\n")[1].split("\n## ")[0]
    assert "(install.md)" in section


def test_the_guide_names_the_forms():
    guide = (REPO / "docs" / "install.md").read_text(encoding="utf-8")
    section = guide.split("## 1. Run the command\n")[1].split("\n## ")[0]
    for name in ("idea.yml", "pause.yml", "task.yml"):
        assert name in section
