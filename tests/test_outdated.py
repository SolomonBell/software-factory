import io
import json
import urllib.error
import urllib.request
from http.client import IncompleteRead

import pytest

from software_factory import outdated
from software_factory.cli import main

ADDRESS = "https://pypi.org/pypi/"
FILE = [{"yanked": False}]
WITHDRAWN = [{"yanked": True}]
HIDDEN = "hidden"  # Kept apart, so the secrets check sees no password.


@pytest.fixture(autouse=True)
def pypi(monkeypatch):
    """Stands in for PyPI. Maps a name to its releases, raw bytes or an error."""
    answers = {}
    asked = []

    def urlopen(url, timeout):
        assert isinstance(url, str) and url.startswith(ADDRESS), url
        assert 0 < timeout <= 30
        name = url.removeprefix(ADDRESS).removesuffix("/json")
        asked.append(name)
        assert name in answers, f"unexpected address: {url}"
        answer = answers[name]
        if isinstance(answer, Exception):
            raise answer
        if isinstance(answer, dict):
            answer = json.dumps({"releases": answer}).encode()
        return io.BytesIO(answer)

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    answers["asked"] = asked
    return answers


def http_error(code):
    return urllib.error.HTTPError(ADDRESS, code, "", None, None)


def write(root, text):
    (root / "pyproject.toml").write_text(text, encoding="utf-8")


def depend(root, *entries):
    write(root, f"[project]\nname = 'app'\ndependencies = {json.dumps(entries)}\n")


ALL_KINDS = """
[project]
name = "My_App"
dependencies = ["flask[async] >=2, <3 ; python_version > '3'", "Typing.Extensions"]

[project.optional-dependencies]
dev = ["pytest>=9,<10"]
all = ["my-app[dev]", "flask>=3"]

[dependency-groups]
lint = ["ruff (>=0.16,<0.17)"]
ci = [{ include-group = "lint" }, "pytest"]
"""


@pytest.mark.parametrize("given", [True, False])
def test_every_package_is_compared(tmp_path, monkeypatch, capsys, pypi, given):
    pypi["flask"] = {"2.9": FILE, "3.1": FILE}
    pypi["typing-extensions"] = {"4.1": FILE}
    pypi["pytest"] = {"9.2.0": FILE, "8.0": FILE}
    pypi["ruff"] = {"0.16.1": FILE, "0.17.8": FILE}
    write(tmp_path, ALL_KINDS)
    if not given:
        monkeypatch.chdir(tmp_path)

    assert main(["outdated", str(tmp_path)] if given else ["outdated"]) == 0

    out, err = capsys.readouterr()
    assert out.splitlines() == [
        "flask: >=2, <3, newest 3.1, not allowed",
        "Typing.Extensions: any version, newest 4.1, allowed",
        "pytest (dev): >=9,<10, newest 9.2.0, allowed",
        "flask (all): >=3, newest 3.1, allowed",
        "ruff (lint): >=0.16,<0.17, newest 0.17.8, not allowed",
        "pytest (ci): any version, newest 9.2.0, allowed",
    ]
    assert err == ""
    # Each package is asked for once, by its name alone.
    assert pypi["asked"] == ["flask", "typing-extensions", "pytest", "ruff"]
    # Nothing in the project changed.
    assert [path.name for path in tmp_path.iterdir()] == ["pyproject.toml"]
    assert (tmp_path / "pyproject.toml").read_text(encoding="utf-8") == ALL_KINDS


@pytest.mark.parametrize(
    "releases, newest",
    [
        ({"1.9": FILE, "1.10": FILE, "1.2": FILE}, "1.10"),
        ({"1.0": FILE, "2.0a1": FILE, "2.0b1": FILE, "2.0rc1": FILE}, "1.0"),
        ({"1.0": FILE, "2.0.dev1": FILE, "2.0.post1.dev1": FILE}, "1.0"),
        ({"1.0": FILE, "2.0": WITHDRAWN, "3.0": []}, "1.0"),
        ({"1.0": FILE, "2.0": WITHDRAWN + FILE}, "2.0"),
        ({"1.0": FILE, "1.0.post1": FILE}, "1.0.post1"),
        ({"2024.1": FILE, "1!1.0": FILE}, "1!1.0"),
        ({"1.0": FILE, "2004-spring": FILE, "9" * 5000: FILE}, "1.0"),
    ],
)
def test_newest_release(pypi, releases, newest):
    pypi["flask"] = releases
    assert outdated.newest("flask") == newest


ORDERED = """1.dev1 1.0a1.dev1 1.0a1 1.0a2 1.0b1 1.0rc1 1.0 1.0+local 1.0+5
1.0.post1.dev1 1.0.post1 1.0.1 1.9 1.10 1!0.1""".split()


def test_versions_are_ordered():
    parsed = [outdated.parse(text) for text in ORDERED]
    assert sorted(reversed(parsed)) == parsed
    assert len(set(parsed)) == len(parsed)


@pytest.mark.parametrize(
    "one, other",
    [
        ("1", "1.0.0"),
        ("v1.0", "1.0"),
        ("1.0-ALPHA.1", "1.0a1"),
        ("1.0pre2", "1.0rc2"),
        ("1.0c2", "1.0rc2"),
        ("1.0-1", "1.0.post1"),
        ("1.0rev3", "1.0.post3"),
        ("1.0a", "1.0a0"),
        ("1.0dev", "1.0.dev0"),
    ],
)
def test_versions_with_two_spellings(one, other):
    assert outdated.parse(one) == outdated.parse(other)


@pytest.mark.parametrize(
    "range, inside, outside",
    [
        ("", "1.0 0.1", ""),
        (">=1.9", "1.9 1.10 1!0.1", "1.8 1.9rc1"),
        ("<=1.9", "1.9.0 1.8", "1.10 1.9.post1"),
        (">1.7", "1.7.1 1.8", "1.7 1.7.0 1.7.post1 1.7+local"),
        (">1.7.post1", "1.7.post2", "1.7.post1"),
        (">1.dev1", "1 1.post1", "1.dev1"),
        ("<2", "1.9", "2 2.0rc1 2.1"),
        ("<2.post1", "2 2rc1", "2.post1 2.post1.dev1"),
        ("<2rc2", "2rc1", "2rc2"),
        ("==1.1", "1.1 1.1.0 1.1+local", "1.1.1 1.1.post1"),
        ("==1.1+local", "1.1+local", "1.1 1.1+other"),
        ("==1.1.*", "1.1 1.1.5 1.1.post1", "1.10 1.2 1!1.1"),
        ("==1.0.*", "1 1.0.3", "1.1"),
        ("!=1.1", "1.2", "1.1 1.1.0"),
        ("!=1.1.*", "1.2 1.10", "1.1 1.1.5"),
        ("~=2.2", "2.2 2.9", "2.1 3.0"),
        ("~=2.2.0", "2.2 2.2.5", "2.3"),
        ("~=1!2.2.post3", "1!2.2.post3 1!2.3", "1!2.2 2.3 1!3"),
        ("===1.0", "1.0", "1.0.0"),
        (">=1, <2, !=1.5", "1.4 1.6", "0.9 1.5 2.0"),
        (">=1,", "1", "0.9"),
    ],
)
def test_ranges(range, inside, outside):
    assert [v for v in inside.split() if not outdated.allows(range, v)] == []
    assert [v for v in outside.split() if outdated.allows(range, v)] == []


@pytest.mark.parametrize(
    "answer, reason",
    [
        (http_error(404), "PyPI does not know this package"),
        (http_error(500), "PyPI answered with error 500"),
        (TimeoutError(), "PyPI could not be reached"),
        (urllib.error.URLError("no network"), "PyPI could not be reached"),
        (IncompleteRead(b""), "PyPI could not be reached"),
        (b"<html>", "PyPI gave an answer that can't be read"),
        (b"[]", "PyPI gave an answer that can't be read"),
        (b"{}", "PyPI gave an answer that can't be read"),
        (b'{"releases": []}', "PyPI gave an answer that can't be read"),
        ({"1.0rc1": FILE}, "PyPI has no finished release of this package"),
        ({}, "PyPI has no finished release of this package"),
    ],
)
def test_a_package_that_fails_does_not_stop_the_next(
    tmp_path, capsys, pypi, answer, reason
):
    pypi["flask"] = answer
    pypi["ruff"] = {"1.0": FILE}
    depend(tmp_path, "flask>=2", "ruff", "flask")

    assert main(["outdated", str(tmp_path)]) == 1

    out, err = capsys.readouterr()
    assert out == "ruff: any version, newest 1.0, allowed\n"
    assert err == f"error: flask: {reason}\n"
    assert pypi["asked"] == ["flask", "ruff"]


@pytest.mark.parametrize(
    "entry, problem",
    [
        (f"tool @ https://me:{HIDDEN}@example.com/x", "tool: comes from an address, "),
        ("tool>=hidden", "tool: its version range can't be read"),
        ("tool 1.0", "tool: its version range can't be read"),
        ("tool>=1,,<2", "tool: its version range can't be read"),
        ("tool>=1.*", "tool: its version range can't be read"),
        ("tool==1.0rc1.*", "tool: its version range can't be read"),
        ("tool>=1+hidden", "tool: its version range can't be read"),
        ("tool~=1", "tool: its version range can't be read"),
        ("-r hidden.txt", "package 1 in the dependencies: can't be read"),
    ],
)
def test_entries_that_cannot_be_compared(tmp_path, capsys, pypi, entry, problem):
    pypi["ruff"] = {"1.0": FILE}
    depend(tmp_path, entry, "ruff")

    assert main(["outdated", str(tmp_path)]) == 1

    out, err = capsys.readouterr()
    assert out == "ruff: any version, newest 1.0, allowed\n"
    assert err.startswith(f"error: {problem}") and err.count("\n") == 1
    assert HIDDEN not in err


def test_no_pyproject(tmp_path, capsys):
    assert main(["outdated", str(tmp_path)]) == 1
    out, err = capsys.readouterr()
    assert (out, err) == ("", f"error: no pyproject.toml in {tmp_path}\n")


@pytest.mark.parametrize(
    "text, problem",
    [
        ("[project", "pyproject.toml is not valid TOML: "),
        ("project = 1", "project in pyproject.toml must be a table"),
        ("[project]\ndynamic = 1", "project.dynamic in pyproject.toml must be a list"),
        (
            "[project]\ndependencies = 'flask'",
            "project.dependencies in pyproject.toml must be a list",
        ),
        (
            "[project]\noptional-dependencies = []",
            "project.optional-dependencies in pyproject.toml must be a table",
        ),
        (
            "[dependency-groups]\ndev = [1]",
            "dependency-groups.dev in pyproject.toml must only hold text",
        ),
    ],
)
def test_a_broken_file_gets_one_line(tmp_path, capsys, text, problem):
    write(tmp_path, text)
    assert main(["outdated", str(tmp_path)]) == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert err.startswith(f"error: {problem}") and err.count("\n") == 1


def test_a_file_that_cannot_be_opened_gets_one_line(tmp_path, capsys):
    (tmp_path / "pyproject.toml").mkdir()
    assert main(["outdated", str(tmp_path)]) == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert err.startswith("error: can't read ") and err.count("\n") == 1


@pytest.mark.parametrize(
    "text, line",
    [
        ("", "no packages in pyproject.toml"),
        (
            "[project]\ndynamic = ['version', 'dependencies']",
            "dependencies: listed outside pyproject.toml, so not checked",
        ),
    ],
)
def test_nothing_to_compare(tmp_path, capsys, text, line):
    write(tmp_path, text)
    assert main(["outdated", str(tmp_path)]) == 0
    assert capsys.readouterr().out == f"{line}\n"


def test_a_group_name_cannot_add_a_line(tmp_path, capsys, pypi):
    pypi["ruff"] = {"1.0": FILE}
    write(tmp_path, '[dependency-groups]\n"a\\nb" = ["ruff", "-x"]')
    assert main(["outdated", str(tmp_path)]) == 1
    out, err = capsys.readouterr()
    assert out == "ruff (a\\nb): any version, newest 1.0, allowed\n"
    assert err == "error: package 2 in group a\\nb: can't be read\n"
