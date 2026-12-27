"""Makes the database of a made-up library, changes its structure and asks it questions.

All books, people and loans are made up. A "day" always means the end of that day.
"""

import argparse
import os
import random
import sqlite3
import sys
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path

DATABASE = Path(__file__).parent / "data" / "library.db"
FIRST_DAY, LAST_DAY = date(2025, 1, 1), date(2025, 6, 30)
DAYS_ALLOWED = 21
OLDEST_SQLITE = (3, 35, 0)  # The first one that can remove a column.

# Two loans of one copy overlap if each begins before the other one ends.
# An open loan has no end yet. The day of a return is free again.
OVERLAP = """
WHEN EXISTS (
    SELECT 1 FROM loans AS other
    WHERE other.copy_id = NEW.copy_id AND other.id <> NEW.id
      AND (other.returned_on IS NULL OR NEW.lent_on < other.returned_on)
      AND (NEW.returned_on IS NULL OR other.lent_on < NEW.returned_on)
)
BEGIN
    SELECT RAISE(ABORT, 'this copy is lent to somebody at that time');
END"""

FIRST_VERSION = [
    # One row is one title. Several authors are separated by "; ", and an empty value
    # means that nobody knows the author.
    """CREATE TABLE books (
        id INTEGER PRIMARY KEY,
        title TEXT NOT NULL CHECK (trim(title) <> ''),
        authors TEXT CHECK (trim(authors) <> '')
    )""",
    # One row is one book on the shelf.
    """CREATE TABLE copies (
        id INTEGER PRIMARY KEY,
        book_id INTEGER NOT NULL REFERENCES books (id) ON DELETE RESTRICT
    )""",
    # One row is one person who may borrow.
    """CREATE TABLE members (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL CHECK (trim(name) <> '')
    )""",
    # One row is one copy, lent once. returned_on is empty while the copy is out.
    # date() gives back the same text only for a real date like 2025-02-28.
    """CREATE TABLE loans (
        id INTEGER PRIMARY KEY,
        copy_id INTEGER NOT NULL REFERENCES copies (id) ON DELETE RESTRICT,
        member_id INTEGER NOT NULL REFERENCES members (id) ON DELETE RESTRICT,
        lent_on TEXT NOT NULL CHECK (lent_on IS date(lent_on)),
        due_on TEXT NOT NULL CHECK (due_on IS date(due_on)),
        returned_on TEXT CHECK (returned_on IS date(returned_on)),
        CONSTRAINT due_after_lent CHECK (due_on >= lent_on),
        CONSTRAINT returned_after_lent CHECK (returned_on >= lent_on)
    )""",
    "CREATE INDEX copies_of_book ON copies (book_id)",
    "CREATE INDEX loans_of_copy ON loans (copy_id, lent_on)",
    "CREATE INDEX loans_of_member ON loans (member_id, lent_on)",
    f"CREATE TRIGGER lent_twice_by_insert AFTER INSERT ON loans {OVERLAP}",
    f"CREATE TRIGGER lent_twice_by_update AFTER UPDATE ON loans {OVERLAP}",
    "PRAGMA user_version = 1",
]

NEW_TABLES = [
    # One row is one author.
    """CREATE TABLE authors (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL UNIQUE CHECK (trim(name) <> '')
    )""",
    # One row is one author of one book. place 1 is the first name on the cover.
    """CREATE TABLE book_authors (
        book_id INTEGER NOT NULL REFERENCES books (id) ON DELETE CASCADE,
        place INTEGER NOT NULL CHECK (place >= 1),
        author_id INTEGER NOT NULL REFERENCES authors (id) ON DELETE RESTRICT,
        PRIMARY KEY (book_id, place),
        UNIQUE (book_id, author_id)
    )""",
    "CREATE INDEX books_of_author ON book_authors (author_id)",
]

# One row is one late copy. On the last allowed day itself, it isn't late yet.
LATE = """
SELECT books.title, copies.id, loans.due_on,
       CAST(julianday(:day) - julianday(loans.due_on) AS INTEGER) AS days_late
FROM loans
JOIN copies ON copies.id = loans.copy_id
JOIN books ON books.id = copies.book_id
WHERE loans.due_on < :day
  AND (loans.returned_on IS NULL OR loans.returned_on > :day)
ORDER BY loans.due_on, loans.id
"""

# One row is one book. The left joins keep books without a loan or without a copy.
HOW_OFTEN = """
SELECT books.title, COUNT(loans.id) AS times
FROM books
LEFT JOIN copies ON copies.book_id = books.id
LEFT JOIN loans ON loans.copy_id = copies.id
GROUP BY books.id
ORDER BY times DESC, books.title, books.id
"""

# One row is one member with the highest number, so a tie gives several rows.
# The number only grows on a day with a loan, so only those days have to be counted.
MOST_AT_ONCE = """
WITH days AS (
    SELECT DISTINCT member_id, lent_on AS day FROM loans
),
held AS (
    SELECT days.member_id, days.day, COUNT(*) AS books
    FROM days
    JOIN loans ON loans.member_id = days.member_id
              AND loans.lent_on <= days.day
              AND (loans.returned_on IS NULL OR loans.returned_on > days.day)
    GROUP BY days.member_id, days.day
),
ranked AS (
    SELECT member_id, books, MIN(day) AS first_day,
           RANK() OVER (ORDER BY books DESC) AS place
    FROM held
    GROUP BY member_id, books
)
SELECT members.name, ranked.books, ranked.first_day
FROM ranked
JOIN members ON members.id = ranked.member_id
WHERE ranked.place = 1
ORDER BY members.name, members.id
"""

UNUSED = "The Encyclopedia of Unused Doors"
# Title, authors, number of copies.
BOOKS = [
    ("A Short History of Lost Socks", "Zoë Quillfeather", 2),
    ("The Cloud Who Hated Rain", "René Marzipan; Zoë Quillfeather", 2),
    ("Soup for Beginners and Ghosts", "Ingrid Øysterbell", 2),
    ("Seven Ways to Fold a River", None, 1),
    ("The Accountant of Dragons", "Barnaby Thistlewick", 2),
    ("Midnight at the Button Factory", "Mirela Wobblestone; Barnaby Thistlewick", 1),
    ("How to Argue with a Lighthouse", "Odalys Crumpetson", 1),
    ("The Snail Express", "René Marzipan", 2),
    (UNUSED, "Cornelius Doorknobb", 1),
    ("Knitting on the Moon", "Ingrid Øysterbell; Tomás Bumblequist; Ada Plumwit", 2),
    ("The Pirate Who Was Allergic to Sand", None, 1),
    ("Goodnight, Grumpy Volcano", "Ada Plumwit", 1),
]
MEMBERS = [
    "Fergus Picklemoor", "Åsa Snickerdoodle", "Lucius Wafflebottom",
    "Noémie Pebblesworth", "Gideon Turnipseed", "Beatrix Fizzlewand",
    "Jürgen Mumblecrust", "Winifred Noodleham",
]  # fmt: skip


class Refused(Exception):
    """The program can't do that, and has changed nothing."""


def connect(path: Path | str) -> sqlite3.Connection:
    """Python opens no transaction by itself here, so transaction() decides alone."""
    connection = sqlite3.connect(path, isolation_level=None)
    # SQLite checks foreign keys only if each connection asks for it.
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


@contextmanager
def transaction(connection: sqlite3.Connection) -> Iterator[None]:
    """All or nothing: an error or Ctrl-C in the middle takes everything back."""
    try:
        connection.execute("BEGIN IMMEDIATE")
        yield
        connection.execute("COMMIT")
    except BaseException:
        connection.rollback()
        raise


def version(connection: sqlite3.Connection) -> int:
    return connection.execute("PRAGMA user_version").fetchone()[0]


def make_first_version(connection: sqlite3.Connection) -> None:
    with transaction(connection):
        for statement in FIRST_VERSION:
            connection.execute(statement)


def fill(connection: sqlite3.Connection) -> None:
    """The same made-up rows each time."""
    # Python promises the same numbers in every version only for random().
    numbers = random.Random(186)

    def pick(count: int) -> int:
        return int(numbers.random() * count)

    with transaction(connection):
        back: dict[int, date] = {}  # When each copy that may be lent is free again.
        for title, authors, count in BOOKS:
            book = connection.execute(
                "INSERT INTO books (title, authors) VALUES (?, ?)", (title, authors)
            ).lastrowid
            for _ in range(count):
                copy = connection.execute(
                    "INSERT INTO copies (book_id) VALUES (?)", (book,)
                ).lastrowid
                if title != UNUSED:
                    back[copy] = FIRST_DAY
        for name in MEMBERS:
            connection.execute("INSERT INTO members (name) VALUES (?)", (name,))
        day = FIRST_DAY
        while day <= LAST_DAY:
            for _ in range(pick(3)):
                free = [copy for copy, free_on in back.items() if free_on <= day]
                if not free:
                    break
                copy, member = free[pick(len(free))], pick(len(MEMBERS)) + 1
                back[copy] = day + timedelta(days=pick(42))
                returned = back[copy].isoformat() if back[copy] <= LAST_DAY else None
                due = day + timedelta(days=DAYS_ALLOWED)
                connection.execute(
                    "INSERT INTO loans"
                    " (copy_id, member_id, lent_on, due_on, returned_on)"
                    " VALUES (?, ?, ?, ?, ?)",
                    (copy, member, day.isoformat(), due.isoformat(), returned),
                )
            day += timedelta(days=1)


def split_authors(book: int, text: str) -> list[str]:
    """The names, or a stop if it isn't clear where one ends."""
    names = text.split("; ")
    if any(not name or name != name.strip() or ";" in name for name in names):
        raise Refused(f"the authors of book {book} can't be split safely: {text!r}")
    if len(set(names)) < len(names):
        raise Refused(f"book {book} names an author twice: {text!r}")
    return names


def change(connection: sqlite3.Connection) -> None:
    """From version 1 to 2: each author gets a row, instead of a text in books."""
    with transaction(connection):
        if (found := version(connection)) != 1:
            raise Refused(f"only version 1 can be changed, and this is version {found}")
        for statement in NEW_TABLES:
            connection.execute(statement)
        old = connection.execute("SELECT id, authors FROM books ORDER BY id").fetchall()
        for book, text in old:
            names = [] if text is None else split_authors(book, text)
            for place, name in enumerate(names, 1):
                connection.execute(
                    "INSERT INTO authors (name) VALUES (?)"
                    " ON CONFLICT (name) DO NOTHING",
                    (name,),
                )
                connection.execute(
                    "INSERT INTO book_authors (book_id, place, author_id)"
                    " SELECT ?, ?, id FROM authors WHERE name = ?",
                    (book, place, name),
                )
        # The old column goes only after the new tables say exactly the same.
        if joined_authors(connection) != dict(old):
            raise Refused("the new tables don't give back the old authors")
        connection.execute("ALTER TABLE books DROP COLUMN authors")
        if connection.execute("PRAGMA foreign_key_check").fetchall():
            raise Refused("some rows point to a row that doesn't exist")
        connection.execute("PRAGMA user_version = 2")


def joined_authors(connection: sqlite3.Connection) -> dict[int, str | None]:
    """The authors of each book in version 2, written as version 1 had them."""
    names: dict[int, list[str]] = {}
    for book, name in connection.execute(
        "SELECT books.id, authors.name FROM books"
        " LEFT JOIN book_authors ON book_authors.book_id = books.id"
        " LEFT JOIN authors ON authors.id = book_authors.author_id"
        " ORDER BY books.id, book_authors.place"
    ):
        names.setdefault(book, []).extend([] if name is None else [name])
    return {book: "; ".join(found) or None for book, found in names.items()}


def late(connection: sqlite3.Connection, day: str) -> list[tuple]:
    """Title, copy, last allowed day and days late of each copy that is late."""
    return connection.execute(LATE, {"day": day}).fetchall()


def how_often(connection: sqlite3.Connection) -> list[tuple]:
    """Title and number of loans of each book."""
    return connection.execute(HOW_OFTEN).fetchall()


def most_at_once(connection: sqlite3.Connection) -> list[tuple]:
    """Name, number of books and first day with it, for each member at the top."""
    return connection.execute(MOST_AT_ONCE).fetchall()


def answers(connection: sqlite3.Connection, day: str) -> str:
    lines = [f"Late at the end of {day}"]
    lines += [
        f"  {title:<37}copy {copy:>2}, due {due}, {days:>3} days late"
        for title, copy, due, days in late(connection, day)
    ] or ["  no book"]
    lines += ["", "How often each book was lent"]
    lines += [f"  {title:<37}{times:>3}" for title, times in how_often(connection)]
    lines += ["", "Most books at the same time"]
    lines += [
        f"  {name:<37}{books:>3}, first on {first_day}"
        for name, books, first_day in most_at_once(connection)
    ] or ["  nobody had a book at the end of a day"]
    return "\n".join(lines)


def count_rows(connection: sqlite3.Connection) -> dict[str, int]:
    tables = connection.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY rowid"
    ).fetchall()
    return {
        name: connection.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0]
        for (name,) in tables
    }


def make(path: Path, day: str) -> str:
    """Makes the whole database in a new file, and gives back the report."""
    connection = connect(path)
    try:
        make_first_version(connection)
        fill(connection)
        rows_before, before = count_rows(connection), answers(connection, day)
        change(connection)
        rows_after, after = count_rows(connection), answers(connection, day)
    finally:
        connection.close()
    if before != after:
        raise Refused("the answers aren't the same after the change")
    lines = [f"{'Rows in each table':<21}version 1  version 2"]
    lines += [
        f"  {name:<19}{rows_before.get(name, '-'):>9}{count:>11}"
        for name, count in rows_after.items()
    ]
    lines += ["", "The answers are the same in both versions.", "", after]
    return "\n".join(lines)


def check_day(text: str) -> str:
    try:
        if date.fromisoformat(text).isoformat() == text:
            return text
    except ValueError:
        pass  # Such as February 30.
    raise Refused(f"--day needs a real date like 2025-06-30, not {text!r}")


def run(target: Path | None, day: str) -> str:
    check_day(day)
    if sqlite3.sqlite_version_info < OLDEST_SQLITE:
        raise Refused(
            f"this needs SQLite 3.35 or newer, and Python has {sqlite3.sqlite_version}"
        )
    if target and target.exists():
        raise Refused(f"{target} exists already, and it is never written over")
    target = target or DATABASE
    target.parent.mkdir(parents=True, exist_ok=True)
    # The file gets its real name only when it is complete.
    with tempfile.TemporaryDirectory(dir=target.parent) as folder:
        new = Path(folder) / "new.db"
        text = make(new, day)
        os.replace(new, target)
    return f"{text}\n\nWrote {target}"


def main(arguments: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Make and ask a made-up library.")
    parser.add_argument(
        "--day", default=LAST_DAY.isoformat(), help="which books are late on this day"
    )
    parser.add_argument(
        "--to", dest="target", type=Path, metavar="FILE", help="a new file to write"
    )
    options = parser.parse_args(arguments)
    try:
        print(run(options.target, options.day))
    except (Refused, OSError, sqlite3.Error) as problem:
        sys.exit(f"Stopped: {problem}")


if __name__ == "__main__":
    main()
