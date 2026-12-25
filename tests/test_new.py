import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from software_factory.cli import main
from software_factory.settings import load

REPO = Path(__file__).parents[1]
SCRIPTS = "Scripts" if os.name == "nt" else "bin"


@pytest.fixture
def here(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    return tmp_path


def files(folder):
    paths = [path for path in folder.rglob("*") if path.is_file()]
    return {path.relative_to(folder).as_posix() for path in paths}


def test_creates_a_small_project(here, capsys):
    assert main(["new", "my-app"]) == 0
    assert files(here) == {
        "my-app/.gitignore",
        "my-app/README.md",
        "my-app/factory.toml",
        "my-app/pyproject.toml",
        "my-app/src/my_app/__init__.py",
        "my-app/tests/test_my_app.py",
    }
    assert not (here / "my-app" / ".git").exists()
    out = capsys.readouterr().out
    assert out == f"my-app: created a Python project in {here / 'my-app'}\n"


def test_new_project_passes_check(here, capsys):
    main(["new", "my-app"])
    assert main(["check", "my-app"]) == 0
    assert "my-app: settings are valid" in capsys.readouterr().out
    created = load(here / "my-app")
    assert created.setup == 'pip install -e ".[dev]"'
    assert created.test == "pytest"


def test_readme_of_the_project_shows_its_commands(here):
    main(["new", "my-app"])
    text = (here / "my-app" / "README.md").read_text(encoding="utf-8")
    assert text.startswith("# my-app\n")
    assert '\npip install -e ".[dev]"\npytest\n' in text
    assert r".venv\Scripts\activate" in text


def test_works_when_installed_and_the_project_works_too(tmp_path):
    """Slow, and needs internet: it installs the factory and the new project."""
    source = tmp_path / "source"
    source.mkdir()
    for name in ("pyproject.toml", "README.md"):
        shutil.copy(REPO / name, source)
    skip = shutil.ignore_patterns("*.egg-info", "__pycache__")
    shutil.copytree(REPO / "src", source / "src", ignore=skip)

    factory = make_venv(tmp_path / "factory-venv")
    run("pip install .", source, factory)
    work = tmp_path / "work"
    work.mkdir()
    run("factory new my-app", work, factory)

    project = work / "my-app"
    commands = load(project)
    own = make_venv(tmp_path / "project-venv")
    run(commands.setup, project, own)
    assert "1 passed" in run(commands.test, project, own)


def make_venv(path):
    """Create a virtual environment, and return variables that activate it."""
    subprocess.run([sys.executable, "-m", "venv", path], check=True, timeout=120)
    env = {
        key: value
        for key, value in os.environ.items()
        # These could let the tests see this repo's code or settings.
        if key not in ("PYTHONPATH", "PYTHONHOME", "PYTEST_ADDOPTS")
    }
    env["PATH"] = f"{path / SCRIPTS}{os.pathsep}{env['PATH']}"
    env["VIRTUAL_ENV"] = str(path)
    return env


def run(command, folder, env):
    done = subprocess.run(
        command,
        shell=True,
        cwd=folder,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        timeout=240,
    )
    assert done.returncode == 0, done.stdout
    return done.stdout


@pytest.mark.parametrize("name", ["notes.txt", ".hidden", "README.md"])
def test_folder_with_a_file_is_left_unchanged(here, capsys, name):
    folder = here / "my-app"
    folder.mkdir()
    (folder / name).write_bytes(b"mine\r\n")
    assert main(["new", "my-app"]) == 1
    assert files(here) == {f"my-app/{name}"}
    assert (folder / name).read_bytes() == b"mine\r\n"
    message = "already exists and isn't empty, so nothing was changed"
    assert message in capsys.readouterr().err


def test_folder_with_an_empty_folder_is_left_unchanged(here):
    (here / "my-app" / "src").mkdir(parents=True)
    assert main(["new", "my-app"]) == 1
    assert list(here.rglob("*")) == [here / "my-app", here / "my-app" / "src"]


def test_empty_folder_is_used(here):
    (here / "my-app").mkdir()
    assert main(["new", "my-app"]) == 0
    assert main(["check", "my-app"]) == 0


def test_file_with_that_name_is_left_unchanged(here, capsys):
    (here / "my-app").write_text("mine")
    assert main(["new", "my-app"]) == 1
    assert (here / "my-app").read_text() == "mine"
    message = "already exists and isn't a folder, so nothing was changed"
    assert message in capsys.readouterr().err


def test_broken_link_is_left_unchanged(here, capsys):
    (here / "my-app").symlink_to(here / "gone")
    assert main(["new", "my-app"]) == 1
    assert list(here.iterdir()) == [here / "my-app"]
    assert "so nothing was changed" in capsys.readouterr().err


def test_folder_that_cannot_be_made_is_a_clear_error(here, capsys, monkeypatch):
    def refuse(*args, **kwargs):
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(Path, "mkdir", refuse)
    assert main(["new", "my-app"]) == 1
    message = "can't create the project in my-app: Permission denied"
    assert message in capsys.readouterr().err


@pytest.mark.parametrize(
    ("name", "reason"),
    [
        *[
            (name, "start with a letter")
            for name in [
                "1app",
                "my app",
                "my.app",
                "../app",
                "a/b",
                "",
                "my-",
                "my--app",
                "app\n",
                "caf\u00e9",
            ]
        ],
        ("a" * 101, "at most 100 characters"),
        ("class", "reserved word"),
        ("json", "already a module in Python"),
        ("JSON", "already a module in Python"),
        # Python 3.11 has these modules, but newer versions don't.
        *[
            (name, "already a module in Python")
            for name in [
                "aifc",
                "asynchat",
                "asyncore",
                "audioop",
                "cgi",
                "cgitb",
                "annotationlib",
                "compression",
                "chunk",
                "crypt",
                "distutils",
                "imghdr",
                "imp",
                "lib2to3",
                "mailcap",
                "msilib",
                "nis",
                "nntplib",
                "ossaudiodev",
                "pipes",
                "smtpd",
                "sndhdr",
                "spwd",
                "sunau",
                "telnetlib",
                "uu",
                "xdrlib",
            ]
        ],
        ("sitecustomize", "clash"),
        ("usercustomize", "clash"),
        ("test", "clash"),
        ("tests", "clash"),
        ("pytest", "clash"),
        ("py", "clash"),
        ("pkg-resources", "clash"),
    ],
)
def test_unusable_name_creates_nothing(tmp_path, monkeypatch, capsys, name, reason):
    # One level down, so that ../app would be noticed too.
    folder = tmp_path / "here"
    folder.mkdir()
    monkeypatch.chdir(folder)
    assert main(["new", name]) == 1
    error = capsys.readouterr().err
    assert f"can't use the name {name!r}" in error
    assert reason in error
    assert list(tmp_path.rglob("*")) == [folder]


@pytest.mark.parametrize(
    ("name", "package"), [("My_App2", "my_app2"), ("a", "a"), ("a" * 100, "a" * 100)]
)
def test_other_usable_names(here, name, package):
    assert main(["new", name]) == 0
    assert (here / name / "src" / package / "__init__.py").is_file()
    assert load(here / name).name == name


@pytest.mark.parametrize("name", ["build", "dist", "my-app"])
def test_git_ignores_none_of_the_created_files(here, name):
    assert main(["new", name]) == 0
    project = here / name
    created = files(project)
    # The ignore settings of whoever runs the tests must not matter.
    git = ["git", "-c", f"core.excludesFile={os.devnull}"]
    subprocess.run([*git, "init", "-q", "--template="], cwd=project, check=True)
    listed = subprocess.run(
        [*git, "ls-files", "--others", "--exclude-standard"],
        cwd=project,
        check=True,
        capture_output=True,
        text=True,
    )
    assert set(listed.stdout.splitlines()) == created


def test_readme_shows_the_command():
    text = (REPO / "README.md").read_text(encoding="utf-8")
    section = text.split("## Starting a new project\n")[1].split("\n## ")[0]
    assert "\nfactory new my-app\n" in section
