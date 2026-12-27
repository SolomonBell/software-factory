"""Checks the example in examples/library, mostly on tiny databases in memory."""

import ast
import contextlib
import importlib.util
import re
import sqlite3
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
LIBRARY = ROOT / "examples" / "library"

spec = importlib.util.spec_from_file_location("made_up_library", LIBRARY / "library.py")
program = importlib.util.module_from_spec(spec)
spec.loader.exec_module(program)

# Title, authors, copies.
SHELF = [
    ("Two copies", "Zoë Å", [1, 2]),
    ("One copy", None, [3]),
    ("Never lent", "B", [4]),
]
# Copy, member, lent, due, returned. Ann is 1, Bob is 2, and Cy is 3.
LOANS = [
    (1, 1, "2025-03-01", "2025-03-22", None),
    (3, 1, "2025-03-01", "2025-03-22", "2025-03-22"),
    (2, 2, "2025-03-05", "2025-03-26", "2025-03-10"),
    (3, 2, "2025-03-22", "2025-04-12", None),
    (2, 2, "2025-03-22", "2025-04-12", None),
]


@pytest.fixture
def opened():
    """Opens databases that are closed after the test."""
    with contextlib.ExitStack() as stack:

        def open_one(path=":memory:"):
            connection = program.connect(path)
            stack.callback(connection.close)
            return connection

        yield open_one


def lend(connection, *loan):
    connection.execute(
        "INSERT INTO loans (copy_id, member_id, lent_on, due_on, returned_on)"
        " VALUES (?, ?, ?, ?, ?)",
        loan,
    )


def tiny(connection, shelf=SHELF, loans=LOANS, wanted=1):
    program.make_first_version(connection)
    for book, (title, authors, copies) in enumerate(shelf, 1):
        connection.execute("INSERT INTO books VALUES (?, ?, ?)", (book, title, authors))
        for copy in copies:
            connection.execute("INSERT INTO copies VALUES (?, ?)", (copy, book))
    for name in ("Ann", "Bob", "Cy"):
        connection.execute("INSERT INTO members (name) VALUES (?)", (name,))
    for loan in loans:
        lend(connection, *loan)
    if wanted == 2:
        program.change(connection)
    return connection


def state(connection):
    """Everything in the database, as text."""
    return program.version(connection), list(connection.iterdump())


def rows(connection, table):
    return connection.execute(f"SELECT * FROM {table} ORDER BY id").fetchall()


# The program with its made-up rows


@pytest.fixture(scope="module")
def made(tmp_path_factory):
    """The database and the text of two runs."""
    results = []
    for name in ("one", "two"):
        folder = tmp_path_factory.mktemp(name)
        text = program.run(folder / "library.db", "2025-06-30")
        report, _, last = text.rpartition("\n\n")
        assert last == f"Wrote {folder / 'library.db'}"
        assert [file.name for file in folder.iterdir()] == ["library.db"]
        results.append((folder / "library.db", report))
    return results


def test_the_program_makes_the_whole_library(made, opened):
    connection = opened(made[0][0])
    assert program.version(connection) == 2
    counts = program.count_rows(connection)
    assert (counts["books"], counts["copies"], counts["members"]) == (12, 18, 8)
    assert counts["loans"] > 100
    assert None in program.joined_authors(connection).values()
    assert (program.UNUSED, 0) in program.how_often(connection)
    [still_open] = connection.execute(
        "SELECT COUNT(*) FROM loans WHERE returned_on IS NULL"
    ).fetchone()
    assert 0 < still_open < counts["loans"]
    names = {
        name for _, name in rows(connection, "members") + rows(connection, "authors")
    }
    assert {"Åsa Snickerdoodle", "Zoë Quillfeather"} <= names


def test_two_runs_give_the_same(made, opened):
    (one, text), (two, again) = made
    assert text == again
    assert state(opened(one)) == state(opened(two))


def test_plain_python_finds_the_same_answers_in_the_made_up_rows(made, opened):
    connection = opened(made[0][0])
    titles = dict(connection.execute("SELECT id, title FROM books"))
    book_of = dict(connection.execute("SELECT id, book_id FROM copies"))
    names = dict(connection.execute("SELECT id, name FROM members"))
    loans = rows(connection, "loans")
    last = "2025-06-30"

    def out(loan, day):
        return loan[3] <= day and (loan[5] is None or loan[5] > day)

    overdue = [
        (titles[book_of[loan[1]]], loan[1], loan[4],
         (date.fromisoformat(last) - date.fromisoformat(loan[4])).days)
        for loan in sorted(loans, key=lambda loan: (loan[4], loan[0]))
        if out(loan, last) and loan[4] < last
    ]  # fmt: skip
    assert overdue and program.late(connection, last) == overdue

    times = {title: 0 for title in titles.values()}
    for loan in loans:
        times[titles[book_of[loan[1]]]] += 1
    assert dict(program.how_often(connection)) == times
    assert sum(times.values()) == len(loans)

    # Every day of the half year, also those without a loan.
    days = [(date(2025, 1, 1) + timedelta(days=n)).isoformat() for n in range(181)]
    assert days[-1] == last
    held = [
        (sum(loan[2] == member and out(loan, day) for loan in loans), day, name)
        for member, name in names.items()
        for day in days
    ]
    top = max(held)[0]
    first = {}
    for number, day, name in held:
        if number == top:
            first.setdefault(name, day)
    assert program.most_at_once(connection) == [
        (name, top, first[name]) for name in sorted(first)
    ]


# The database refuses nonsense


FREE = ("2025-05-01", "2025-05-22")
TAKEN = "this copy is lent to somebody at that time"
NONSENSE = {
    "missing copy": ((99, 1, *FREE, None), "FOREIGN KEY"),
    "missing member": ((4, 99, *FREE, None), "FOREIGN KEY"),
    "return before the loan": ((4, 1, *FREE, "2025-04-30"), "returned_after_lent"),
    "due before the loan": ((4, 1, "2025-05-01", "2025-04-30", None), "due_after_lent"),
    "no such day": ((4, 1, "2025-02-30", "2025-05-22", None), "CHECK"),
    "short date": ((4, 1, "2025-2-3", "2025-05-22", None), "CHECK"),
    "return on no such day": ((4, 1, *FREE, "2025-06-31"), "CHECK"),
    "two open loans": ((1, 2, *FREE, None), TAKEN),
    "into a returned loan": ((2, 1, "2025-03-09", "2025-03-30", "2025-03-12"), TAKEN),
    "around another": ((2, 1, "2025-03-04", "2025-03-25", "2025-03-11"), TAKEN),
    "open before another": ((2, 1, "2025-03-04", "2025-03-25", None), TAKEN),
}


@pytest.mark.parametrize("wanted", [1, 2])
def test_the_database_itself_refuses_nonsense(opened, wanted):
    connection = tiny(opened(), wanted=wanted)
    before = state(connection)
    for name, (loan, reason) in NONSENSE.items():
        with pytest.raises(sqlite3.IntegrityError, match=reason):
            lend(connection, *loan)
            pytest.fail(f"accepted: {name}")
    for statement, reason in (
        ("INSERT INTO books (title) VALUES (' ')", "CHECK"),
        ("DELETE FROM books WHERE id = 1", "FOREIGN KEY"),
        ("DELETE FROM copies WHERE id = 1", "FOREIGN KEY"),
        ("DELETE FROM members WHERE id = 1", "FOREIGN KEY"),
        ("UPDATE loans SET returned_on = '2025-03-23' WHERE id = 3", TAKEN),
        ("UPDATE loans SET copy_id = 1 WHERE id = 4", TAKEN),
    ):
        with pytest.raises(sqlite3.IntegrityError, match=reason):
            connection.execute(statement)
            pytest.fail(f"accepted: {statement}")
    assert state(connection) == before


@pytest.mark.parametrize("wanted", [1, 2])
def test_a_copy_may_be_lent_again_on_the_day_it_comes_back(opened, wanted):
    connection = tiny(opened(), wanted=wanted)
    lend(connection, 4, 1, "2025-05-01", "2025-05-22", "2025-05-04")
    lend(connection, 4, 2, "2025-05-04", "2025-05-25", "2025-05-04")
    lend(connection, 4, 3, "2025-05-04", "2025-05-25", None)
    assert len(rows(connection, "loans")) == len(LOANS) + 3


# The change of the structure

ODD = [
    ("Same title", "René Œ; Zoë Å; Łucja", [1, 2]),
    ("Same title", None, [3]),
    ("Alone", "Zoë Å", [4]),
    ("No copy", "O'Neil, Jr.", []),
]


def test_the_change_keeps_every_row(opened):
    connection = tiny(opened(), shelf=ODD)
    tables = ("copies", "members", "loans")
    before = {table: rows(connection, table) for table in tables}
    books = rows(connection, "books")
    program.change(connection)
    assert program.version(connection) == 2
    assert {table: rows(connection, table) for table in tables} == before
    assert rows(connection, "books") == [(id, title) for id, title, _ in books]
    assert program.joined_authors(connection) == {id: text for id, _, text in books}
    assert rows(connection, "authors") == [
        (1, "René Œ"), (2, "Zoë Å"), (3, "Łucja"), (4, "O'Neil, Jr.")
    ]  # fmt: skip
    assert connection.execute("SELECT * FROM book_authors").fetchall() == [
        (1, 1, 1), (1, 2, 2), (1, 3, 3), (3, 1, 2), (4, 1, 4)
    ]  # fmt: skip


def test_an_empty_database_gets_the_same_structure(opened):
    empty, full = opened(), tiny(opened(), shelf=ODD, wanted=2)
    program.make_first_version(empty)
    program.change(empty)
    assert program.version(empty) == 2
    assert set(program.count_rows(empty).values()) == {0}
    query = "SELECT type, name, tbl_name, sql FROM sqlite_master ORDER BY name"
    assert empty.execute(query).fetchall() == full.execute(query).fetchall()


@pytest.mark.parametrize("text", ["A; A", "A; ", "; A", "A;  B", " A", "A;B", "A;"])
def test_authors_that_cannot_be_split_safely_stop_the_change(opened, text):
    connection = tiny(opened(), shelf=[*SHELF, ("Odd", text, [])])
    before = state(connection)
    with pytest.raises(program.Refused, match="book 4 "):
        program.change(connection)
    assert state(connection) == before


def test_a_row_that_points_nowhere_stops_the_change(opened):
    connection = tiny(opened())
    connection.execute("PRAGMA foreign_keys = OFF")
    lend(connection, 99, 1, *FREE, None)
    before = state(connection)
    with pytest.raises(program.Refused, match="doesn't exist"):
        program.change(connection)
    assert state(connection) == before


def test_a_second_change_is_refused(opened):
    connection = tiny(opened(), wanted=2)
    before = state(connection)
    with pytest.raises(program.Refused, match="this is version 2"):
        program.change(connection)
    assert state(connection) == before


class Breaks(sqlite3.Connection):
    """Raises instead of running the statement when `left` is used up."""

    left = None

    def execute(self, *arguments):
        if self.left is not None:
            self.left -= 1
            if self.left < 0:
                raise KeyboardInterrupt
        return super().execute(*arguments)


def test_a_stop_at_any_statement_leaves_nothing_half_done():
    with contextlib.closing(
        sqlite3.connect(":memory:", isolation_level=None, factory=Breaks)
    ) as connection:
        tiny(connection)
        before = state(connection)
        stops = 0
        while True:
            connection.left = stops
            try:
                program.change(connection)
                break
            except KeyboardInterrupt:
                connection.left = None
                assert not connection.in_transaction
                assert state(connection) == before
                stops += 1
        connection.left = None
        assert stops > 10
        assert program.version(connection) == 2


KILLED = """
import importlib.util, os, sqlite3, sys
spec = importlib.util.spec_from_file_location("library", sys.argv[1])
program = importlib.util.module_from_spec(spec)
spec.loader.exec_module(program)

class Dies(sqlite3.Connection):
    def execute(self, statement, *values):
        if statement == "PRAGMA user_version = 2":
            os._exit(9)
        return super().execute(statement, *values)

connection = sqlite3.connect(sys.argv[2], isolation_level=None, factory=Dies)
connection.execute("PRAGMA cache_size = 1")
program.change(connection)
"""


def test_a_killed_change_is_undone_when_the_file_is_opened_again(tmp_path, opened):
    path = tmp_path / "library.db"
    connection = program.connect(path)
    program.make_first_version(connection)
    program.fill(connection)
    before = state(connection)
    connection.close()
    whole = path.read_bytes()
    command = [sys.executable, "-c", KILLED, str(LIBRARY / "library.py"), str(path)]
    assert subprocess.run(command).returncode == 9
    # Part of the change is really in the file, or this test would show nothing.
    assert path.read_bytes() != whole
    connection = opened(path)
    assert state(connection) == before
    program.change(connection)
    assert program.version(connection) == 2


# The three answers, worked out by hand


@pytest.mark.parametrize("wanted", [1, 2])
@pytest.mark.parametrize("step", [1, -1])
def test_the_answers_are_those_worked_out_by_hand(opened, wanted, step):
    connection = tiny(opened(), loans=LOANS[::step], wanted=wanted)
    # The last allowed day of copies 1 and 3. Copy 3 comes back on it.
    assert program.late(connection, "2025-03-22") == []
    assert program.late(connection, "2025-03-23") == [
        ("Two copies", 1, "2025-03-22", 1)
    ]
    first, *others = program.late(connection, "2025-04-13")
    assert first == ("Two copies", 1, "2025-03-22", 22)
    # These two have the same day, so the number of the loan decides.
    assert (
        others
        == [
            ("One copy", 3, "2025-04-12", 1),
            ("Two copies", 2, "2025-04-12", 1),
        ][::step]
    )
    assert program.how_often(connection) == [
        ("Two copies", 3), ("One copy", 2), ("Never lent", 0)
    ]  # fmt: skip
    assert program.most_at_once(connection) == [
        ("Ann", 2, "2025-03-01"), ("Bob", 2, "2025-03-22")
    ]  # fmt: skip


def test_a_loan_that_came_back_too_late_was_late_until_the_day_before(opened):
    loan = (4, 1, "2025-05-01", "2025-05-22", "2025-05-25")
    connection = tiny(opened(), loans=[loan])
    assert program.late(connection, "2025-05-24") == [
        ("Never lent", 4, "2025-05-22", 2)
    ]
    assert program.late(connection, "2025-05-25") == []


def test_a_book_given_back_on_the_day_of_the_next_does_not_add_up(opened):
    loans = [
        (1, 1, "2025-05-01", "2025-05-22", "2025-05-08"),
        (2, 1, "2025-05-08", "2025-05-29", "2025-05-09"),
    ]
    connection = tiny(opened(), loans=loans)
    assert program.most_at_once(connection) == [("Ann", 1, "2025-05-01")]


def test_without_loans_nobody_is_at_the_top(opened):
    connection = tiny(opened(), loans=[])
    assert program.most_at_once(connection) == []
    text = program.answers(connection, "2025-05-01")
    assert "nobody had a book" in text and "no book\n" in text


def test_equal_titles_and_books_without_a_copy_keep_their_own_row(opened):
    connection = tiny(opened(), shelf=ODD)
    assert program.how_often(connection) == [
        ("Same title", 3), ("Same title", 2), ("Alone", 0), ("No copy", 0)
    ]  # fmt: skip


# The command


def refused(*arguments):
    with pytest.raises(SystemExit) as stop:
        program.main(list(arguments))
    return stop.value.code


def test_a_file_that_exists_is_never_written_over(tmp_path):
    path = tmp_path / "mine.db"
    path.write_text("mine")
    assert "exists already" in refused("--to", str(path))
    assert path.read_text() == "mine"


@pytest.mark.parametrize("day", ["2025-02-30", "30.06.2025", "20250630", "now"])
def test_a_wrong_day_is_refused(tmp_path, day):
    answer = refused("--day", day, "--to", str(tmp_path / "new.db"))
    assert answer == f"Stopped: --day needs a real date like 2025-06-30, not {day!r}"
    assert list(tmp_path.iterdir()) == []


def test_an_old_sqlite_is_refused_before_anything_is_made(tmp_path, monkeypatch):
    monkeypatch.setattr(program.sqlite3, "sqlite_version_info", (3, 34, 1))
    assert "3.35 or newer" in refused("--to", str(tmp_path / "new.db"))
    assert list(tmp_path.iterdir()) == []


def test_the_usual_file_is_replaced_only_when_the_new_one_is_ready(
    tmp_path, monkeypatch, capsys
):
    path = tmp_path / "data" / "library.db"
    monkeypatch.setattr(program, "DATABASE", path)
    path.parent.mkdir()
    path.write_text("old")

    def fails(connection):
        raise program.Refused("a stop in the middle")

    with monkeypatch.context() as broken:
        broken.setattr(program, "change", fails)
        assert refused() == "Stopped: a stop in the middle"
    assert path.read_text() == "old"
    program.main(["--day", "2025-01-01"])
    assert "Late at the end of 2025-01-01\n  no book\n" in capsys.readouterr().out
    assert [file.name for file in path.parent.iterdir()] == ["library.db"]
    assert path.read_bytes().startswith(b"SQLite format 3")


# What a reader sees


def test_the_readme_shows_the_real_answers(made):
    readme = (LIBRARY / "README.md").read_text(encoding="utf-8")
    [block] = re.findall(r"^```text\n(.*?)\n```$", readme, re.M | re.S)
    assert block == made[0][1]


def test_only_pythons_own_modules_are_used_and_none_for_a_connection():
    tree = ast.parse((LIBRARY / "library.py").read_text(encoding="utf-8"))
    used = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            used |= {name.name.partition(".")[0] for name in node.names}
        elif isinstance(node, ast.ImportFrom):
            used.add(node.module.partition(".")[0])
    assert "sqlite3" in used
    assert used <= sys.stdlib_module_names
    network = {"socket", "ssl", "http", "urllib", "ftplib", "smtplib", "asyncio"}
    assert not used & (network | {"subprocess", "importlib"})


def test_the_example_is_linked_where_a_reader_looks():
    assert "examples/library/README.md" in (ROOT / "README.md").read_text("utf-8")
    assert "../examples/library)" in (ROOT / "docs" / "using-it.md").read_text("utf-8")
