import io
import json
import sys
import urllib.error
import urllib.request
from http.client import IncompleteRead

import pytest

from software_factory.cli import main

ADDRESS = "https://pypi.org/pypi/"
HIDDEN = "hidden"  # Kept apart, so the secrets check sees no password.
NOT_PINNED = "not checked, because it isn't name==version"


@pytest.fixture(autouse=True)
def pypi(monkeypatch):
    """Stands in for PyPI. Maps name/version to its problems, raw bytes or an error."""
    answers = {}
    asked = []

    def urlopen(url, timeout):
        assert isinstance(url, str) and url.startswith(ADDRESS), url
        assert url.endswith("/json"), url
        assert 0 < timeout <= 30
        path = url.removeprefix(ADDRESS).removesuffix("/json")
        asked.append(path)
        assert path in answers, f"unexpected address: {url}"
        answer = answers[path]
        if isinstance(answer, Exception):
            raise answer
        if isinstance(answer, list):
            answer = json.dumps({"vulnerabilities": answer}).encode()
        return io.BytesIO(answer)

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    answers["asked"] = asked
    return answers


def problem(id, aliases=(), fixed_in=(), withdrawn=None):
    return {
        "id": id,
        "aliases": list(aliases),
        "fixed_in": list(fixed_in),
        "withdrawn": withdrawn,
    }


def run(monkeypatch, capsys, text):
    """The exit code, stdout and stderr for a given input."""
    monkeypatch.setattr(sys, "stdin", io.StringIO(text))
    code = main(["vulnerable"])
    return code, *capsys.readouterr()


def test_every_version_is_looked_up(monkeypatch, capsys, pypi):
    for path in ("flask/3.0", "my-pkg/1.0", "torch/1.0%2Bcu118", "flask/2.0"):
        pypi[path] = []
    text = "# a comment\r\nflask==3.0\r\n\r\n  My_Pkg==1.0  \r\n"
    text += "torch==1.0+cu118\r\nflask==3.0\r\nflask==2.0\r\n"

    result = run(monkeypatch, capsys, text)

    assert result == (0, "no known security problems in 4 packages\n", "")
    assert pypi["asked"] == [
        "flask/3.0",
        "my-pkg/1.0",
        "torch/1.0%2Bcu118",
        "flask/2.0",
    ]


def test_each_problem_is_shown(monkeypatch, capsys, pypi):
    pypi["jinja2/2.4.1"] = [
        problem("PYSEC-1", ["CVE-2014-0012", "GHSA-a"], ["2.7.2", "2.7.3"]),
        problem("GHSA-b", [], ["2.8"]),
        problem("GHSA-c"),
    ]
    pypi["django/1.0"] = [problem("CVE-2020-1", [], ["1.1"])]

    code, out, err = run(monkeypatch, capsys, "jinja2==2.4.1\nDjango==1.0\n")

    assert code == 1
    assert out.splitlines() == [
        "jinja2 2.4.1: PYSEC-1 (CVE-2014-0012), fixed in 2.7.2, 2.7.3",
        "jinja2 2.4.1: GHSA-b, fixed in 2.8",
        "jinja2 2.4.1: GHSA-c, no fixed version listed",
        "Django 1.0: CVE-2020-1, fixed in 1.1",
    ]
    assert err == "error: found 4 known security problems in 2 packages\n"


@pytest.mark.parametrize(
    "entries, line",
    [
        (
            [
                problem("PYSEC-1", ["GHSA-a"], ["2.0"]),
                problem("GHSA-a", ["PYSEC-1", "CVE-2020-1"], ["2.0", "1.5"]),
            ],
            "PYSEC-1 (CVE-2020-1), fixed in 2.0, 1.5",
        ),
        (
            # The first two are only joined by the third.
            [
                problem("PYSEC-1", [], ["1.0"]),
                problem("GHSA-a", ["CVE-2020-2"], ["2.0"]),
                problem("OSV-1", ["GHSA-a", "PYSEC-1", "CVE-2020-3"], ["3.0"]),
            ],
            "PYSEC-1 (CVE-2020-2, CVE-2020-3), fixed in 1.0, 2.0, 3.0",
        ),
        (
            [problem("PYSEC-1", ["CVE-2020-1"]), problem("GHSA-a", ["CVE-2020-1"])],
            "PYSEC-1 (CVE-2020-1), no fixed version listed",
        ),
        (
            [{"id": "PYSEC-1", "aliases": None}],
            "PYSEC-1, no fixed version listed",
        ),
    ],
)
def test_entries_for_one_problem_count_once(monkeypatch, capsys, pypi, entries, line):
    pypi["tool/1.0"] = entries

    code, out, err = run(monkeypatch, capsys, "tool==1.0")

    assert (code, out) == (1, f"tool 1.0: {line}\n")
    assert err == "error: found 1 known security problem in 1 package\n"


def test_withdrawn_problems_do_not_count(monkeypatch, capsys, pypi):
    pypi["tool/1.0"] = [problem("PYSEC-1", withdrawn="2024-01-01T00:00:00Z")]

    result = run(monkeypatch, capsys, "tool==1.0\n")

    assert result == (0, "no known security problems in 1 package\n", "")


def test_a_withdrawn_problem_beside_a_real_one(monkeypatch, capsys, pypi):
    pypi["tool/1.0"] = [
        problem("PYSEC-1", ["CVE-2020-1"], ["9.0"], withdrawn="2024-01-01T00:00:00Z"),
        problem("GHSA-a", ["PYSEC-1"], ["2.0"]),
    ]

    code, out, _ = run(monkeypatch, capsys, "tool==1.0\n")

    assert (code, out) == (1, "tool 1.0: GHSA-a, fixed in 2.0\n")


@pytest.mark.parametrize(
    "line, label",
    [
        ("-e /home/me/app", "-e /home/me/app"),
        (f"-e git+https://me:{HIDDEN}@example.com/x.git@abc#egg=app", "app"),
        (f"-e git+https://me:{HIDDEN}@example.com/x.git", "an address"),
        (f"--index-url https://me:{HIDDEN}@example.com/simple", "an address"),
        (f"tool @ https://me:{HIDDEN}@example.com/x", "tool"),
        ("tool @ file:///x", "tool"),
        ("tool===1.0", "tool===1.0"),
        ("tool==hidden", "tool==hidden"),
        ("tool==1.0 ; python_version > '3'", "tool==1.0 ; python_version > '3'"),
        ("tool", "tool"),
    ],
)
def test_other_lines_are_not_checked(monkeypatch, capsys, pypi, line, label):
    pypi["ruff/1.0"] = []

    code, out, err = run(monkeypatch, capsys, f"{line}\nruff==1.0\n")

    assert (code, out) == (1, "")
    assert err == f"error: line 1: {label}: {NOT_PINNED}\n"
    assert HIDDEN not in out + err.replace("tool==hidden", "")
    assert pypi["asked"] == ["ruff/1.0"]


def http_error(code):
    return urllib.error.HTTPError(ADDRESS, code, "", None, None)


UNREADABLE = "PyPI gave an answer that can't be read"


@pytest.mark.parametrize(
    "answer, reason",
    [
        (http_error(404), "PyPI does not know this version"),
        (http_error(500), "PyPI answered with error 500"),
        (TimeoutError(), "PyPI could not be reached"),
        (urllib.error.URLError("no network"), "PyPI could not be reached"),
        (IncompleteRead(b""), "PyPI could not be reached"),
        (b"<html>", UNREADABLE),
        (b"[]", UNREADABLE),
        (b"{}", UNREADABLE),
        (b'{"vulnerabilities": null}', UNREADABLE),
        (b'{"vulnerabilities": {}}', UNREADABLE),
        (["PYSEC-1"], UNREADABLE),
        ([{"aliases": []}], UNREADABLE),
        ([{"id": "PYSEC-1", "aliases": "CVE-2020-1"}], UNREADABLE),
        ([{"id": "PYSEC-1", "fixed_in": [2]}], UNREADABLE),
    ],
)
def test_a_failed_lookup_does_not_stop_the_next(
    monkeypatch, capsys, pypi, answer, reason
):
    pypi["flask/1.0"] = answer
    pypi["ruff/1.0"] = [problem("PYSEC-2", [], ["2.0"])]

    code, out, err = run(monkeypatch, capsys, "flask==1.0\nruff==1.0\n")

    assert (code, out) == (1, "ruff 1.0: PYSEC-2, fixed in 2.0\n")
    assert err.splitlines() == [
        f"error: flask 1.0: not checked, because {reason}",
        "error: found 1 known security problem in 1 package",
    ]


def test_all_is_not_fine_after_a_failed_lookup(monkeypatch, capsys, pypi):
    pypi["flask/1.0"] = TimeoutError()
    pypi["ruff/1.0"] = []

    code, out, _ = run(monkeypatch, capsys, "flask==1.0\nruff==1.0\n")

    assert (code, out) == (1, "")


@pytest.mark.parametrize("text", ["", "\n\n", "# only a comment\n"])
def test_no_packages_is_not_fine(monkeypatch, capsys, text):
    code, out, err = run(monkeypatch, capsys, text)

    assert (code, out) == (1, "")
    assert err == "error: no packages given, so nothing was checked\n"


def test_input_that_is_not_utf_8(monkeypatch, capsys):
    stdin = io.TextIOWrapper(io.BytesIO(b"\xff\xfe"), encoding="utf-8")
    monkeypatch.setattr(sys, "stdin", stdin)

    assert main(["vulnerable"]) == 1

    out, err = capsys.readouterr()
    assert out == ""
    assert err.startswith("error: the input is not UTF-8: ") and err.count("\n") == 1


def test_text_from_pypi_cannot_add_a_line(monkeypatch, capsys, pypi):
    pypi["tool/1.0"] = [problem("PYSEC-1\nerror: x", [], ["2\r3"])]

    code, out, _ = run(monkeypatch, capsys, "tool==1.0\n")

    assert (code, out) == (1, "tool 1.0: PYSEC-1\\nerror: x, fixed in 2\\r3\n")
