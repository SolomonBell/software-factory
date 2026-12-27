import re
from pathlib import Path

import pytest
from conftest import guide_part

from software_factory import untested
from software_factory.cli import main

ROOT = Path(__file__).parent.parent


def record(name, **lines):
    """A file's part of a report. l12=0 says that line 12 was never run."""
    data = [f"DA:{line[1:]},{hits}" for line, hits in lines.items()]
    return "\n".join([f"SF:{name}", *data, "end_of_record", ""])


def lines(total, missed):
    """A file of so many lines, the first of which weren't run."""
    return {f"l{n}": int(n > missed) for n in range(1, total + 1)}


SEVERAL = "".join(
    record(name, **lines(total, missed))
    for name, total, missed in [
        ("b.js", 10, 2),
        ("full.js", 4, 0),
        ("most.js", 1000, 3),
        ("a.js", 2, 2),
        ("one.js", 1000, 1),
    ]
)


@pytest.fixture
def show(tmp_path, capsys):
    """Write a report and give the exit code and what the command prints."""

    def run(report, *options):
        path = tmp_path / "lcov.info"
        data = report if isinstance(report, bytes) else report.encode()
        path.write_bytes(data)
        code = main(["untested", str(path), *options])
        out, err = capsys.readouterr()
        return code, out, err

    return run


def test_the_files_with_the_most_lines_not_run_come_first(show, tmp_path):
    assert show(SEVERAL) == (
        0,
        "most.js: 3 of 1000 lines not run, 99% run\n"
        "  lines 1-3\n"
        "a.js: 2 of 2 lines not run, 0% run\n"
        "  lines 1-2\n"
        "b.js: 2 of 10 lines not run, 80% run\n"
        "  lines 1-2\n"
        "one.js: 1 of 1000 lines not run, 99% run\n"
        "  line 1\n"
        "\n"
        "Total: 8 of 2016 lines not run, 99% run, in 5 files\n",
        "",
    )
    assert [path.name for path in tmp_path.iterdir()] == ["lcov.info"]
    assert (tmp_path / "lcov.info").read_bytes() == SEVERAL.encode()


def test_a_report_where_every_line_was_run(show):
    out = "Every line in the report was run.\n\n"
    out += "Total: 0 of 1 line not run, 100% run, in 1 file\n"
    assert show(record("a.js", l1=3)) == (0, out, "")


@pytest.mark.parametrize(
    "data, expected",
    [
        ({"l20": 0}, "line 20"),
        ({"l12": 0, "l13": 0, "l14": 0}, "lines 12-14"),
        ({"l12": 0, "l18": 0}, "lines 12-18"),
        ({"l12": 0, "l13": 1, "l14": 0}, "lines 12, 14"),
        ({"l31": 0, "l5": 1, "l20": 0, "l2": 0, "l1": 0}, "lines 1-2, 20-31"),
    ],
)
def test_the_lines_not_run_are_shown_as_ranges(show, data, expected):
    code, out, _ = show(record("a.js", **data))
    assert code == 0
    assert out.splitlines()[1] == f"  {expected}"


def test_the_limit_hides_files_but_not_their_totals(show):
    total = "Total: 8 of 2016 lines not run, 99% run, in 5 files\n"
    assert show(SEVERAL, "--limit", "1") == (
        0,
        "most.js: 3 of 1000 lines not run, 99% run\n  lines 1-3\n\n"
        f"{total}Not shown: 3 more files with lines that no test ran\n",
        "",
    )
    out = show(SEVERAL, "--limit", "3")[1]
    assert out.endswith(f"{total}Not shown: 1 more file with lines that no test ran\n")


def test_10_files_are_shown_without_a_limit(show):
    report = "".join(record(f"{n:02}.js", l1=0) for n in range(11))
    out = show(report)[1]
    assert re.findall(r"^\d\d\.js", out, re.MULTILINE) == [
        f"{n:02}.js" for n in range(10)
    ]
    assert "Total: 11 of 11 lines not run, 0% run, in 11 files\n" in out
    assert "Not shown: 1 more file " in out


@pytest.mark.parametrize("limit", ["0", "-1", "x"])
def test_the_limit_must_be_1_or_more(show, capsys, limit):
    with pytest.raises(SystemExit) as stopped:
        show(SEVERAL, "--limit", limit)
    assert stopped.value.code == 2
    err = capsys.readouterr().err
    assert f"--limit: must be a whole number, 1 or more, not '{limit}'" in err


def test_the_same_file_several_times_is_added_up(show):
    report = (
        record("./src/a.js", l1=0, l5=0)
        + record("src/a.js", l5=2, l6=0)
        + "SF:src//a.js\nDA:7,0\nDA:7,1\nend_of_record\n"
    )
    assert show(report) == (
        0,
        "src/a.js: 2 of 4 lines not run, 50% run\n  lines 1, 6\n\n"
        "Total: 2 of 4 lines not run, 50% run, in 1 file\n",
        "",
    )


NODE = """TN:
SF:src/price.js
FN:1,price
FNDA:1,price
FNF:1
FNH:1
BRDA:1,0,0,1
BRF:1
BRH:1
DA:1,1
DA:2,0
LH:1
LF:2
end_of_record
"""

COVERAGE = """# A comment
SF:src/price.js
DA:1,1,7URou3io0zReBkk69lEb/Q
DA:2,0,+tAl9Ch1Ch1zBkk69lEbAA

LF:2
LH:1
FN:2,8,price
FNDA:1,price
end_of_record
"""


@pytest.mark.parametrize("report", [NODE, COVERAGE])
@pytest.mark.parametrize("ending", ["\n", "\r\n"])
def test_the_reports_of_real_tools(show, report, ending):
    data = b"\xef\xbb\xbf" + report.replace("\n", ending).encode()
    code, out, err = show(data)
    assert (code, err) == (0, "")
    assert out.startswith("src/price.js: 1 of 2 lines not run, 50% run\n  line 2\n")


@pytest.mark.parametrize("mark", ["\r", "\u2028"])
def test_a_name_with_an_unusual_line_break_stays_on_one_line(show, mark):
    out = show(record(f"a{mark}b.js", l1=0))[1]
    assert out.startswith(f"a{ascii(mark)[1:-1]}b.js: 1 of 1 line not run")


@pytest.mark.parametrize(
    "report, problem",
    [
        (b"\xff\xfe", "is not an LCOV report: it is not UTF-8 text"),
        ('{"total": 1}\n', "line 1 can't be read"),
        ("All files 90%\n", "line 1 can't be read"),
        ("SF:a\nDA:1,x\nend_of_record\n", "line 2 can't be read"),
        ("SF:a\nDA:-1,1\nend_of_record\n", "line 2 can't be read"),
        ("SF:a\nDA:1\nend_of_record\n", "line 2 can't be read"),
        (f"SF:a\nDA:1,{'9' * 5000}\nend_of_record\n", "line 2 can't be read"),
        ("TN:\nDA:1,1\n", "line 2 can't be read"),
        ("end_of_record\n", "line 1 can't be read"),
        ("SF:\nDA:1,1\nend_of_record\n", "line 1 can't be read"),
        ("SF:a\nDA:1,1\nSF:b\n", "line 3 can't be read"),
        ("SF:a\nDA:1,1\n", "is cut off: it ends inside a file"),
        ("", "has no lines in it"),
        ("TN:\n", "has no lines in it"),
        ("SF:a\nend_of_record\n", "has no lines in it"),
    ],
)
def test_a_report_that_cannot_be_read(show, tmp_path, report, problem):
    code, out, err = show(report)
    assert (code, out) == (1, "")
    assert len(err.splitlines()) == 1
    assert err.startswith(f"error: {tmp_path / 'lcov.info'} ")
    assert problem in err


@pytest.mark.parametrize("name", ["gone.info", "."])
def test_a_report_that_cannot_be_opened(tmp_path, capsys, name):
    path = tmp_path / name
    assert main(["untested", str(path)]) == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert len(err.splitlines()) == 1
    assert err.startswith(f"error: can't read {path}: ")


def test_the_page_shows_how():
    page = (ROOT / "docs" / "commands.md").read_text("utf-8")
    assert "node --test --experimental-test-coverage --test-reporter=lcov" in page
    assert "coverage run --source=src -m pytest\ncoverage lcov -o lcov.info" in page
    assert "A line that was run isn't always a line that was checked" in page
    section = guide_part("untested")
    example = re.search(r"```text\n(.*?)```", section, re.DOTALL)[1]
    price = {1: 1, 2: 1, 3: 0, 6: 1, 7: 0, 8: 1, 11: 1, 12: 0}
    files = {"src/price.py": price, "src/unused.py": {1: 0, 2: 0}}
    assert example == untested.text(files, 10) + "\n"
