"""Lists the lines that no test ran, from a coverage report in the LCOV format.

Only lines in the report count. Python's coverage leaves out blank lines and comments,
but Node lists them, and Node 22 lists the test files too. A file that no test loads is
missing from Node's report. With --source, coverage includes it.
"""

import re
from pathlib import Path, PurePosixPath

from software_factory.errors import FactoryError

# A line's number and how often it was run. Some tools add a checksum. The limit on
# digits is far above any real count, and keeps int() from failing on a longer one.
DATA = re.compile(r"DA:(\d{1,18}),(\d{1,18})(?:,[^,]*)?", re.ASCII)
# The records that aren't needed here, such as TN:, FN: and BRDA:.
OTHER = re.compile(r"(?!DA:|SF:)[A-Z]+:.*", re.DOTALL)

Files = dict[str, dict[int, int]]  # File, then line number, then times it was run.


class UntestedError(FactoryError):
    """The report can't be read. Says why."""


def read(path: Path) -> Files:
    """Read a report, adding up what it says about the same file more than once."""
    files: Files = {}
    lines = None  # Those of the file that is being read, if one is.
    # Only \n ends a line, as a file's name may hold unusual line breaks.
    for number, record in enumerate(_load(path).split("\n"), 1):
        record = record.removesuffix("\r")
        if not record.strip() or record.startswith("#"):
            continue
        outside = lines is None
        if outside and record.startswith("SF:") and len(record) > 3:
            name = str(PurePosixPath(record.removeprefix("SF:")))
            lines = files.setdefault(name, {})
        elif not outside and record == "end_of_record":
            lines = None
        elif not outside and (found := DATA.fullmatch(record)):
            line, hits = int(found[1]), int(found[2])
            lines[line] = lines.get(line, 0) + hits
        elif not OTHER.fullmatch(record):
            message = f"{path} is not an LCOV report: line {number} can't be read"
            raise UntestedError(message)
    if lines is not None:
        message = f"{path} is cut off: it ends inside a file, so totals would be wrong"
        raise UntestedError(message)
    if not any(files.values()):
        raise UntestedError(f"{path} has no lines in it, so there is nothing to show")
    return files


def _load(path: Path) -> str:
    try:
        return path.read_bytes().decode("utf-8-sig")
    except OSError as error:
        raise UntestedError(f"can't read {path}: {error.strerror}") from None
    except UnicodeDecodeError:
        message = f"{path} is not an LCOV report: it is not UTF-8 text"
        raise UntestedError(message) from None


def text(files: Files, limit: int) -> str:
    """The files with the most lines not run, and the totals of all files."""
    measured = {name: lines for name, lines in files.items() if lines}
    missed = {name: list(lines.values()).count(0) for name, lines in measured.items()}
    worst = sorted(
        (name for name in measured if missed[name]),
        key=lambda name: (-missed[name], name),
    )
    shown = []
    for name in worst[:limit]:
        shown.append(f"{name}: {_share(missed[name], len(measured[name]))}")
        word = "line" if missed[name] == 1 else "lines"
        shown.append(f"  {word} {_ranges(measured[name])}")
    if not worst:
        shown.append("Every line in the report was run.")
    total = _share(sum(missed.values()), sum(map(len, measured.values())))
    end = [f"Total: {total}, in {_count(len(measured), 'file')}"]
    if hidden := len(worst[limit:]):
        more = _count(hidden, "more file")
        end.append(f"Not shown: {more} with lines that no test ran")
    return "\n".join([*shown, "", *end])


def _share(missed: int, lines: int) -> str:
    # Rounded down, so that 100% means that every line was run.
    percent = (lines - missed) * 100 // lines
    return f"{missed} of {_count(lines, 'line')} not run, {percent}% run"


def _count(number: int, word: str) -> str:
    return f"{number} {word}" if number == 1 else f"{number} {word}s"


def _ranges(lines: dict[int, int]) -> str:
    """The lines not run, such as 12-18, 20. Only a line that was run ends a range,
    so blank lines and comments, which a report leaves out, don't."""
    ranges: list[list[int]] = []
    joins = False
    for number in sorted(lines):
        if not lines[number]:
            if joins:
                ranges[-1][1] = number
            else:
                ranges.append([number, number])
        joins = not lines[number]
    return ", ".join(
        str(first) if first == last else f"{first}-{last}" for first, last in ranges
    )
