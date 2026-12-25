import re

import pytest
from conftest import output, refusal


@pytest.fixture
def untested(factory, tmp_path):
    def run(report, *options):
        data = report if isinstance(report, bytes) else report.encode()
        (tmp_path / "lcov.info").write_bytes(data)
        return factory("untested", tmp_path / "lcov.info", *options)

    return run


@pytest.fixture
def lines(untested):
    """The printed lines that aren't blank."""

    def run(report, *options):
        text = output(untested(report, *options))
        return [line.strip() for line in text.splitlines() if line.strip()]

    return run


def record(name, hits):
    data = [f"DA:{line},{count}" for line, count in hits.items()]
    return "\n".join([f"SF:{name}", *data, "end_of_record", ""])


def missed(name, total, count):
    """A file of so many lines. The first ones weren't run."""
    return record(name, {n: int(n > count) for n in range(1, total + 1)})


SEVERAL = (
    missed("b.js", 10, 2)
    + missed("full.js", 4, 0)
    + missed("most.js", 1000, 3)
    + missed("a.js", 2, 2)
    + missed("one.js", 1000, 1)
)


def numbers(text):
    return [int(n) for n in re.findall(r"\d+", text)]


def names(found):
    return [m[1] for line in found if (m := re.match(r"(\S+\.js):", line))]


def about(found, name):
    """The numbers after the name on a file's line, or on the line of the total."""
    (line,) = [line for line in found if line.startswith(f"{name}:")]
    return numbers(line.removeprefix(f"{name}:"))


def ranges(found, name):
    """The ranges below a file's line."""
    start = next(i for i, line in enumerate(found) if line.startswith(f"{name}:"))
    return re.findall(r"\d+(?:-\d+)?", found[start + 1])


def test_order_and_shares(lines):
    found = lines(SEVERAL)
    assert names(found) == ["most.js", "a.js", "b.js", "one.js"]
    assert about(found, "most.js") == [3, 1000, 99]
    assert about(found, "a.js") == [2, 2, 0]
    assert about(found, "b.js") == [2, 10, 80]
    assert about(found, "one.js") == [1, 1000, 99]
    assert about(found, "Total")[:3] == [8, 2016, 99]


@pytest.mark.parametrize(
    ("hits", "expected"),
    [
        ({20: 0}, ["20"]),
        ({12: 0, 13: 0, 14: 0}, ["12-14"]),
        ({12: 0, 18: 0}, ["12-18"]),
        ({12: 0, 13: 1, 14: 0}, ["12", "14"]),
        ({31: 0, 5: 1, 20: 0, 2: 0, 1: 0}, ["1-2", "20-31"]),
    ],
)
def test_ranges(lines, hits, expected):
    assert ranges(lines(record("a.js", hits)), "a.js") == expected


def test_the_limit(lines):
    found = lines(SEVERAL, "--limit", "1")
    assert names(found) == ["most.js"]
    assert about(found, "Total")[:3] == [8, 2016, 99]
    # The number of hidden files can be on any line, but not among the ranges.
    below = next(i for i, line in enumerate(found) if line.startswith("most.js:")) + 1
    rest = [
        numbers(line) for i, line in enumerate(found) if i not in (below - 1, below)
    ]
    assert any(3 in found for found in rest)


def test_10_files_are_the_default(lines):
    report = "".join(record(f"{n:02}.js", {1: 0}) for n in range(11))
    assert names(lines(report)) == [f"{n:02}.js" for n in range(10)]
    assert len(names(lines(report, "--limit", "11"))) == 11


@pytest.mark.parametrize("limit", ["0", "-1", "x"])
def test_a_wrong_limit(untested, limit):
    assert refusal(untested(SEVERAL, "--limit", limit))


def test_everything_was_run(lines):
    found = lines(record("a.js", {1: 3, 2: 1}))
    assert not names(found)
    assert about(found, "Total")[:3] == [0, 2, 100]


def test_the_same_file_several_times(lines):
    report = record("./src/a.js", {1: 0, 5: 0}) + record("src/a.js", {5: 2, 6: 0})
    report += "SF:src//a.js\nDA:7,0\nDA:7,1\nLF:50\nLH:3\nend_of_record\n"
    found = lines(report)
    assert names(found) == ["src/a.js"]
    assert about(found, "src/a.js") == [2, 4, 50]
    assert ranges(found, "src/a.js") == ["1", "6"]


NODE = "TN:\nSF:a.js\nFN:1,price\nFNDA:1,price\nFNF:1\nFNH:1\nBRDA:1,0,0,1\nBRF:1\n"
NODE += "BRH:1\nDA:1,1\nDA:2,0\nLH:1\nLF:2\nend_of_record\n"
PYTHON = "# A comment\nSF:a.js\nDA:1,1,7URou3io0zReBkk69lEb/Q\n"
PYTHON += "DA:2,0,+tAl9Ch1Ch1zBkk69lEbAA\n\nLF:2\nLH:1\nFN:2,8,price\nend_of_record\n"


@pytest.mark.parametrize("report", [NODE, PYTHON])
@pytest.mark.parametrize("ending", ["\n", "\r\n"])
@pytest.mark.parametrize("mark", [b"", b"\xef\xbb\xbf"])
def test_reports_of_real_tools(lines, report, ending, mark):
    found = lines(mark + report.replace("\n", ending).encode())
    assert about(found, "a.js") == [1, 2, 50]
    assert ranges(found, "a.js") == ["2"]


@pytest.mark.parametrize(
    ("report", "line"),
    [
        (b"\xff\xfe", None),
        ('{"total": 1}\n', None),
        ("SF:a\nDA:1,x\nend_of_record\n", 2),
        ("SF:a\nDA:1,1\nDA:-1,1\nend_of_record\n", 3),
        ("SF:a\nDA:1\nend_of_record\n", 2),
        (f"SF:a\nDA:1,{'9' * 5000}\nend_of_record\n", None),
        ("TN:\nDA:1,1\n", 2),
        ("SF:a\nDA:1,1\n", None),
        ("", None),
        ("TN:\n", None),
        ("SF:a\nend_of_record\n", None),
    ],
)
def test_a_report_that_cannot_be_read(untested, report, line):
    result = untested(report)
    error = refusal(result)
    assert (result.returncode, result.stdout) == (1, b"")
    assert len(error.strip().splitlines()) == 1
    if line:
        assert re.search(rf"\bline {line}\b", error, re.IGNORECASE)


@pytest.mark.parametrize("name", ["gone.info", "."])
def test_a_report_that_cannot_be_opened(factory, name):
    result = factory("untested", name)
    assert len(refusal(result).strip().splitlines()) == 1
    assert result.returncode == 1


@pytest.mark.parametrize("mark", ["\r", "\u2028", "\x0b"])
def test_an_odd_name_cannot_fake_a_line(untested, mark):
    text = output(untested(record(f"a{mark}Total: 0 of 0", {1: 0})))
    assert len([x for x in text.splitlines() if x.startswith("Total:")]) == 1


def test_the_docs_show_how(project):
    names = ("README.md", "docs/commands.md")
    text = "\n".join((project / name).read_text() for name in names)
    assert "factory untested" in text
    assert "--test-reporter=lcov" in text
    assert "coverage lcov" in text
