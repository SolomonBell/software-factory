import os
import re
import shutil
import subprocess
import sys
from html.parser import HTMLParser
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
    assert_protects_the_rules(created)


def assert_protects_the_rules(created):
    assert created.protects(".claude/agents/builder.md")
    assert created.protects(".claude/settings.json")
    assert created.protects("schedule.toml")
    assert not created.protects("src/app.js")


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
    for name in ("src", ".claude", ".github/ISSUE_TEMPLATE"):
        shutil.copytree(REPO / name, source / name, ignore=skip)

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
    text = (REPO / "docs" / "commands.md").read_text(encoding="utf-8")
    section = text.split("## Starting a new project\n")[1].split("\n## ")[0]
    assert "\nfactory new my-app\n" in section


def test_readme_explains_both_kinds():
    text = (REPO / "docs" / "commands.md").read_text(encoding="utf-8")
    section = text.split("## Starting a new project\n")[1].split("\n## ")[0]
    assert "create a small Python project" in section
    assert "\nfactory new my-app\n" in section
    assert "create a small web page" in section
    assert "\nfactory new my-app --kind web\n" in section


def test_kind_python_is_the_default(here):
    assert main(["new", "my-app"]) == 0
    (here / "my-app").rename(here / "default")
    assert main(["new", "my-app", "--kind", "python"]) == 0
    assert contents(here / "my-app") == contents(here / "default")


def contents(folder):
    return {name: (folder / name).read_bytes() for name in files(folder)}


def test_unknown_kind_creates_nothing(here, capsys):
    with pytest.raises(SystemExit) as stopped:
        main(["new", "my-app", "--kind", "game"])
    assert stopped.value.code == 2
    assert "invalid choice: 'game'" in capsys.readouterr().err
    assert list(here.iterdir()) == []


@pytest.fixture
def page(here):
    """The folder of a new web page called my-app."""
    assert main(["new", "my-app", "--kind", "web"]) == 0
    return here / "my-app"


def test_creates_a_web_page(here, capsys):
    assert main(["new", "my-app", "--kind", "web"]) == 0
    page = here / "my-app"
    assert files(page) == {
        ".gitignore",
        ".vercelignore",
        "README.md",
        "app.js",
        "factory.toml",
        "greet.js",
        "index.html",
        "style.css",
        "tests/greet.test.mjs",
    }
    assert capsys.readouterr().out == f"my-app: created a web page in {page}\n"


def test_web_page_passes_check(page, capsys):
    assert main(["check", "my-app"]) == 0
    assert "my-app: settings are valid" in capsys.readouterr().out
    assert load(page).test == "node --test"
    assert load(page).setup is None
    assert_protects_the_rules(load(page))


def test_test_of_the_web_page_passes_and_can_fail(page):
    need_node()
    passed = run_web_test(page)
    assert passed.returncode == 0, passed.stdout
    assert re.search(r"\bpass 1\b", passed.stdout)
    code = page / "greet.js"
    code.write_text(code.read_text(encoding="utf-8").replace("Hello", "Bye"))
    failed = run_web_test(page)
    assert failed.returncode != 0
    assert re.search(r"\bfail 1\b", failed.stdout)


# Submits the form of app.js with a name, and prints the greeting. The form is a
# stand-in for the one on the page, with a field that must not be empty.
SUBMIT = """
const { readFileSync } = require("node:fs");
const { runInThisContext } = require("node:vm");
const person = { value: process.argv[1] };
const output = { textContent: "nothing" };
let submit;
const standIn = {
  elements: { person },
  addEventListener: (type, handler) => { submit = handler; },
  querySelector: () => output,
  reportValidity: () => person.value !== "",
};
globalThis.document = { querySelector: () => standIn };
for (const file of ["greet.js", "app.js"]) {
  runInThisContext(readFileSync(file, "utf8"));
}
submit({ preventDefault() {} });
console.log(output.textContent);
"""


@pytest.mark.parametrize(
    ("name", "shown"), [(" Ada ", "Hello, Ada!"), ("   ", "nothing")]
)
def test_web_page_greets_a_name_but_not_only_spaces(page, name, shown):
    need_node()
    assert "required" in read_page(page).all("input")[0]
    ran = subprocess.run(
        ["node", "-e", SUBMIT, name],
        cwd=page,
        check=True,
        capture_output=True,
        encoding="utf-8",
        timeout=60,
    )
    assert ran.stdout == f"{shown}\n"


def need_node():
    """Skip a test where Node is missing, but never on GitHub, which has it."""
    if shutil.which("node"):
        return
    if os.environ.get("GITHUB_ACTIONS") == "true":
        pytest.fail("Node is not installed, but this test must run on GitHub")
    pytest.skip("Node is not installed")


def run_web_test(project):
    # These could change how Node runs the test or shows its result.
    env = {
        key: value
        for key, value in os.environ.items()
        if key not in ("NODE_OPTIONS", "NODE_TEST_CONTEXT")
    }
    return subprocess.run(
        load(project).test,
        shell=True,
        cwd=project,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        encoding="utf-8",
        timeout=60,
    )


@pytest.mark.parametrize(
    ("on_github", "outcome"),
    [("true", pytest.fail.Exception), ("", pytest.skip.Exception)],
)
def test_missing_node_skips_except_on_github(monkeypatch, on_github, outcome):
    monkeypatch.setattr(shutil, "which", lambda name: None)
    monkeypatch.setenv("GITHUB_ACTIONS", on_github)
    with pytest.raises(outcome, match="Node is not installed"):
        need_node()


def test_readme_of_the_web_page_shows_its_command(page):
    text = (page / "README.md").read_text(encoding="utf-8")
    assert text.startswith("# my-app\n")
    assert f"\n{load(page).test}\n" in text


def test_git_ignores_no_file_of_the_web_page(page):
    created = files(page)
    # The ignore settings of whoever runs the tests must not matter.
    git = ["git", "-c", f"core.excludesFile={os.devnull}"]
    subprocess.run([*git, "init", "-q", "--template="], cwd=page, check=True)
    (page / ".env").touch()
    listed = subprocess.run(
        [*git, "ls-files", "--others", "--exclude-standard"],
        cwd=page,
        check=True,
        capture_output=True,
        text=True,
    )
    assert set(listed.stdout.splitlines()) == created


class Page(HTMLParser):
    """Collects each tag with its attributes, and the text of the title."""

    def __init__(self, text):
        super().__init__()
        self.tags = []
        self.title = ""
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

    def handle_data(self, data):
        if self.tags and self.tags[-1][0] == "title":
            self.title += data

    def all(self, tag):
        return [attrs for name, attrs in self.tags if name == tag]


def read_page(folder):
    return Page((folder / "index.html").read_text(encoding="utf-8"))


def test_web_page_uses_only_its_own_files(page):
    links = [
        attrs[key]
        for _, attrs in read_page(page).tags
        for key in ("src", "href")
        if key in attrs
    ]
    assert sorted(links) == ["app.js", "greet.js", "style.css"]
    assert all((page / link).is_file() for link in links)


def test_web_page_opens_without_a_server(page):
    """Browsers refuse to load modules from a folder."""
    assert all("type" not in script for script in read_page(page).all("script"))


def test_web_page_has_a_title_and_fits_a_narrow_screen(page):
    found = read_page(page)
    assert found.title.strip() == "my-app"
    assert found.all("html") == [{"lang": "en"}]
    viewport = {"name": "viewport", "content": "width=device-width, initial-scale=1"}
    assert viewport in found.all("meta")
    style = (page / "style.css").read_text(encoding="utf-8")
    assert not re.search(r"(?<!max-)width:\s*[\d.]+px", style)


def test_web_page_works_with_a_keyboard(page):
    found = read_page(page)
    assert len(found.all("form")) == 1
    assert [button["type"] for button in found.all("button")] == ["submit"]
    fields = [field["id"] for field in found.all("input")]
    assert fields == [label["for"] for label in found.all("label")] == ["person"]
    assert all(int(attrs.get("tabindex", 0)) <= 0 for _, attrs in found.tags)
    style = (page / "style.css").read_text(encoding="utf-8")
    assert ":focus-visible {" in style
    assert not re.search(r"outline:\s*(none|0)", style)


def test_web_page_has_light_and_dark_colors(page):
    style = (page / "style.css").read_text(encoding="utf-8")
    assert "color-scheme: light dark;" in style
    light, dark = style.split("@media (prefers-color-scheme: dark) {")
    names = set(re.findall(r"--[\w-]+(?=:)", light))
    assert names
    assert set(re.findall(r"--[\w-]+(?=:)", dark)) == names


@pytest.mark.parametrize("name", ["json", "class", "tests", "a" * 100])
def test_web_page_can_have_a_name_that_python_uses(here, name):
    assert main(["new", name, "--kind", "web"]) == 0
    assert load(here / name).name == name


@pytest.mark.parametrize("name", ["../app", "my app", "<b>", "a" * 101])
def test_unusable_name_creates_no_web_page(tmp_path, monkeypatch, capsys, name):
    # One level down, so that ../app would be noticed too.
    folder = tmp_path / "here"
    folder.mkdir()
    monkeypatch.chdir(folder)
    assert main(["new", name, "--kind", "web"]) == 1
    assert f"can't use the name {name!r}" in capsys.readouterr().err
    assert list(tmp_path.rglob("*")) == [folder]


def test_folder_with_a_file_gets_no_web_page(here, capsys):
    (here / "my-app").mkdir()
    (here / "my-app" / "index.html").write_bytes(b"mine")
    assert main(["new", "my-app", "--kind", "web"]) == 1
    assert contents(here) == {"my-app/index.html": b"mine"}
    assert "so nothing was changed" in capsys.readouterr().err


def test_a_web_page_does_not_publish_its_tests_and_settings(page):
    hidden = (page / ".vercelignore").read_text().split()
    assert {"tests/", "factory.toml"} <= set(hidden)
    assert not {"index.html", "style.css", "greet.js", "app.js"} & set(hidden)
