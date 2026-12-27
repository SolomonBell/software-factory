"""Starts a small Python project or web page that already passes its test."""

import keyword
import re
import sys
from pathlib import Path

from software_factory import init, settings, web

# What this can create, and what to call it.
KINDS = {"python": "Python project", "web": "web page"}

SETUP = 'pip install -e ".[dev]"'
TEST = "pytest"

# Leaves room for the longer file names that Python's tools make from the name.
MAX_NAME = 100

# Modules that only some Python versions from 3.11 to 3.14 have. The new project
# supports all of them, so these are refused whichever Python runs this. Found by
# comparing sys.stdlib_module_names of each version.
NOT_IN_ALL = {
    "aifc",
    "annotationlib",
    "asynchat",
    "asyncore",
    "audioop",
    "cgi",
    "cgitb",
    "chunk",
    "compression",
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
}

# A package with one of these names would clash with the project's own tests or
# with a tool that its setup installs. Python itself loads sitecustomize and
# usercustomize when it starts.
TAKEN = {
    "colorama",
    "iniconfig",
    "packaging",
    "pip",
    "pkg_resources",
    "pluggy",
    "py",
    "pygments",
    "pytest",
    "setuptools",
    "sitecustomize",
    "test",
    "tests",
    "usercustomize",
}

PYPROJECT = """\
[build-system]
requires = ["setuptools>=77"]
build-backend = "setuptools.build_meta"

[project]
name = "{name}"
version = "0.1.0"
readme = "README.md"
requires-python = ">=3.11"
dependencies = []

[project.optional-dependencies]
dev = ["pytest>=9,<10"]

[tool.setuptools.packages.find]
where = ["src"]

[tool.pytest.ini_options]
testpaths = ["tests"]
"""

PACKAGE = '''\
def greet(name: str) -> str:
    """A small example. Replace it with your own code."""
    return f"Hello, {name}!"
'''

PACKAGE_TEST = """\
from {package} import greet


def test_greet_uses_the_name():
    assert greet("Ada") == "Hello, Ada!"
"""

README = """\
# {name}

A small Python project. The code is in `src/{package}` and the tests are in
`tests`.

## Development

Needs Python 3.11 or newer. Create a virtual environment and activate it:

```sh
python -m venv .venv
source .venv/bin/activate     # on Windows: .venv\\Scripts\\activate
```

Then install the project and run its tests:

```sh
{setup}
{test}
```
"""

GITIGNORE = """\
__pycache__/
.pytest_cache/
*.egg-info/
/build/
/dist/
.venv/
.env
"""


def create(name: str, parent: Path = Path("."), kind: str = "python") -> Path:
    """Write the project into a new or empty folder, and return that folder."""
    _check_name(name)
    if kind == "web":
        files, test, setup = web.files(name), web.TEST, None
    else:
        files, test, setup = _files(name, _package(name)), TEST, SETUP
    root = parent / name
    files[settings.FILENAME] = init.render(root, test, name, setup).decode()
    try:
        _check_folder(root)
        for path, text in files.items():
            _write(root / path, text)
    except OSError as error:
        problem = f"can't create the project in {root}: {error.strerror}"
        raise settings.SettingsError([problem]) from None
    return root


def _check_name(name: str) -> None:
    """Refuse a name that isn't safe as a folder, whatever the kind of project."""
    problem = None
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9]*([-_][A-Za-z0-9]+)*", name):
        problem = (
            "start with a letter, and use only the letters a to z, digits, "
            "and single - or _ between them"
        )
    elif len(name) > MAX_NAME:
        problem = f"use at most {MAX_NAME} characters"
    _refuse(name, problem)


def _package(name: str) -> str:
    """The name to import the project by, if Python and its tools allow it."""
    problem = None
    package = name.lower().replace("-", "_")
    if keyword.iskeyword(package):
        problem = f"{package} is a reserved word in Python"
    elif package in sys.stdlib_module_names | NOT_IN_ALL:
        problem = f"{package} is already a module in Python"
    elif package in TAKEN:
        problem = f"{package} would clash with the project's tests or tools"
    _refuse(name, problem)
    return package


def _refuse(name: str, problem: str | None) -> None:
    if problem:
        raise settings.SettingsError([f"can't use the name {name!r}: {problem}"])


def _check_folder(root: Path) -> None:
    problem = None
    if root.is_dir():
        if any(root.iterdir()):
            problem = "already exists and isn't empty"
    elif root.exists() or root.is_symlink():
        problem = "already exists and isn't a folder"
    if problem:
        raise settings.SettingsError([f"{root} {problem}, so nothing was changed"])


def _files(name: str, package: str) -> dict[str, str]:
    return {
        "pyproject.toml": PYPROJECT.format(name=name),
        f"src/{package}/__init__.py": PACKAGE,
        f"tests/test_{package}.py": PACKAGE_TEST.format(package=package),
        "README.md": README.format(name=name, package=package, setup=SETUP, test=TEST),
        ".gitignore": GITIGNORE,
    }


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # Mode x never overwrites, even if the file appeared a moment ago.
    with path.open("x", encoding="utf-8", newline="\n") as file:
        file.write(text)
