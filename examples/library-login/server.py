"""Adds a sign-in for the staff to the web page of ../library-page.

    python examples/library-login/server.py

Everybody can look at the books. Only somebody who signed in can mark one as returned.

GET  /api/me         who is signed in: {"name": null} if nobody is
GET  /api/loans      the books that are on loan, only for the staff
POST /api/sign-in    {"name": "...", "password": "..."}
POST /api/sign-out   {}
POST /api/return     {"loan": NUMBER}, only for the staff

All other addresses are those of ../library-page. staff.py makes the accounts.
"""

import argparse
import hashlib
import importlib.util
import json
import math
import re
import secrets
import signal
import sqlite3
import sys
import tempfile
import threading
import time
from contextlib import closing
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load(name: str, path: Path):
    """Another program as a module. Python must leave no folder next to it."""
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    before, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = before
    return module


page = load("page_of_the_login", HERE.parent / "library-page" / "server.py")
staff = load("staff_of_the_login", HERE / "staff.py")
library, Wrong = page.library, page.Wrong

PORT = 5214
SESSION_SECONDS = 30 * 60  # From the sign-in on, also for somebody who is busy.
MOST_TRIES = 5  # Wrong ones of everybody together, within the next time.
PAUSE_SECONDS = 5 * 60
LONGEST_BODY = 4096  # Bytes.
LAST_LOAN = 999_999_999
COOKIE = "library_staff"
clock = time.monotonic  # Can't be moved like the time of day. Tests replace it.

FILES = {
    "/staff.css": ("staff.css", "text/css; charset=utf-8"),
    "/staff.js": ("staff.js", "text/javascript; charset=utf-8"),
}
HEAD_LINES = """    <link rel="stylesheet" href="/staff.css">
    <script src="/staff.js" type="module"></script>
"""

WRONG_SIGN_IN = "The name or the password is wrong."
PAUSE = f"Too many wrong tries. Try again in {PAUSE_SECONDS // 60} minutes."
SIGN_IN_FIRST = "Only the staff can do this. Please sign in."
OTHER_WEBSITE = "Only the library's own page can do this."
ONLY_POST = "Only POST works here."
ONLY_JSON = "The content must have the type application/json."
NO_LENGTH = "The request must say how long its content is, with Content-Length."
TOO_LONG = f"The content can have at most {LONGEST_BODY} bytes."
WRONG_JSON = "The content must be complete JSON in UTF-8."
NO_FIELDS = "This address takes nothing after a question mark."
SIGN_IN_FIELDS = "Send name and password, both as text, and nothing else."
SIGN_OUT_FIELDS = "Send {} and nothing else."
RETURN_FIELDS = f"Send loan, a whole number from 1 to {LAST_LOAN}, and nothing else."
NO_LOAN = "There is no loan with this number."
RETURNED_ALREADY = "This book was returned already."

# Not who has the book, because the page doesn't need it.
ON_LOAN = """
SELECT loans.id AS loan, books.title, copies.id AS copy, loans.due_on AS due
FROM loans
JOIN copies ON copies.id = loans.copy_id
JOIN books ON books.id = copies.book_id
WHERE loans.returned_on IS NULL
ORDER BY loans.due_on, loans.id
"""
# The check and the change are one step, so two people can't both return it.
RETURN = "UPDATE loans SET returned_on = ? WHERE id = ? AND returned_on IS NULL"


class Pause(Wrong):
    """Too many wrong tries. Holds the seconds until the next one is allowed too."""

    def __init__(self, seconds: int):
        super().__init__(429, PAUSE)
        self.seconds = seconds


class Door:
    """Knows who may sign in and who is signed in. A restart forgets the second."""

    def __init__(self, key: bytes, people: dict):
        self.key, self.people, self.nobody = key, people, staff.make_nobody()
        self.wrong_tries: list[float] = []
        self.trying = threading.Lock()
        # The hash of each session's number, with the name and the end.
        self.sessions: dict[bytes, tuple[str, float]] = {}
        self.changing = threading.Lock()

    def sign_in(self, name: str, password: str, old: str) -> tuple[str, str]:
        """The name as it was added, and a new number. The old number ends."""
        found = self.check(name, password)
        new = secrets.token_urlsafe(32)
        with self.changing:
            now = clock()
            self.sessions.pop(digest(old), None)
            self.sessions = {
                number: session
                for number, session in self.sessions.items()
                if session[1] > now
            }
            self.sessions[digest(new)] = (found, now + SESSION_SECONDS)
        return found, new

    def check(self, name: str, password: str) -> str:
        # One after the other. Otherwise many at once would all still be allowed, and
        # each one needs a lot of memory.
        with self.trying:
            start = clock() - PAUSE_SECONDS
            self.wrong_tries = [at for at in self.wrong_tries if at > start]
            if len(self.wrong_tries) >= MOST_TRIES:
                raise Pause(max(1, math.ceil(self.wrong_tries[0] - start)))
            person = self.people.get(staff.simple(name))
            # An unknown name does the same work, or the time would give it away.
            right = staff.is_right(password, person or self.nobody, self.key)
            if person and right:
                return person.name
            self.wrong_tries.append(clock())
            raise Wrong(401, WRONG_SIGN_IN)

    def who(self, number: str) -> str | None:
        with self.changing:
            name, end = self.sessions.get(digest(number), (None, 0))
            return name if name is not None and clock() < end else None

    def sign_out(self, number: str) -> None:
        with self.changing:
            self.sessions.pop(digest(number), None)


def digest(number: str) -> bytes:
    """A plain hash is enough here, because nobody can guess 32 random bytes."""
    return hashlib.sha256(number.encode()).digest()


def make_cookie(number: str, seconds: int) -> str:
    # A real website needs "Secure" too. The README says why it isn't here.
    return f"{COOKIE}={number}; HttpOnly; SameSite=Strict; Path=/; Max-Age={seconds}"


# The questions and the changes


def on_loan(database: Path) -> dict:
    uri = f"{database.as_uri()}?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as connection:
        rows = connection.execute(ON_LOAN)
        names = [column[0] for column in rows.description]
        return {"loans": [dict(zip(names, row, strict=True)) for row in rows]}


def give_back(database: Path, loan: int) -> dict:
    with closing(library.connect(database)) as connection:
        with library.transaction(connection):
            changed = connection.execute(RETURN, (page.LAST_DAY, loan)).rowcount
        if not changed:
            known = connection.execute("SELECT 1 FROM loans WHERE id = ?", (loan,))
            if known.fetchone():
                raise Wrong(409, RETURNED_ALREADY)
            raise Wrong(404, NO_LOAN)
    return {"loan": loan, "returned_on": page.LAST_DAY}


# The server


class Handler(page.Handler):
    extra: tuple = ()  # More headers for this one answer.

    def find(self) -> tuple[str, bytes]:
        """Every request goes through here. Whatever has no rule here is left to the
        old page, which can only read."""
        address, mark, _ = self.path.partition("?")
        if address in CHANGING:
            return as_answer(self.change(address, mark))
        if self.command == "POST":
            raise Wrong(405, page.WRONG_METHOD)
        if address in READING:
            self.check_host()
            self.check_rules(address, mark)
            return as_answer(READING[address](self))
        if address == "/":
            self.check_host()
            return page.FILES["/"][1], self.server.page
        if address in FILES:
            self.check_host()
            name, kind = FILES[address]
            return kind, (HERE / name).read_bytes()
        return super().find()

    def change(self, address: str, mark: str) -> dict:
        host = self.check_host()
        if self.command != "POST":
            raise Wrong(405, ONLY_POST)
        length = self.check_change(host)
        self.check_rules(address, mark)
        return CHANGING[address](self, self.read_content(length))

    do_POST = page.Handler.do_GET  # It asks find() and answers, also after an error.

    # What has to be right before anything else is looked at

    def check_host(self) -> str:
        if self.request_version == "HTTP/0.9":  # The oldest kind has no headers.
            raise Wrong(400, page.WRONG_REQUEST)
        host = self.only("Host")
        if not page.OWN_NAME.fullmatch(host):
            raise Wrong(403, page.WRONG_HOST)
        return host

    def check_rules(self, address: str, mark: str) -> None:
        if address not in OPEN_TO_ALL and self.who() is None:
            raise Wrong(401, SIGN_IN_FIRST)
        if mark:
            raise Wrong(400, NO_FIELDS)

    def check_change(self, host: str) -> int:
        """Browsers say which website a request comes from, and no website can change
        that. SameSite alone would let in another port of this computer."""
        if self.only("Origin") != f"http://{host}":
            raise Wrong(403, OTHER_WEBSITE)
        kind = self.only("Content-Type").partition(";")[0]
        if kind.strip().lower() != "application/json":
            raise Wrong(415, ONLY_JSON)
        length = self.only("Content-Length")
        if "Transfer-Encoding" in self.headers or not re.fullmatch("[0-9]+", length):
            raise Wrong(411, NO_LENGTH)
        # Python refuses to read a number with thousands of digits.
        if len(length) > 9 or int(length) > LONGEST_BODY:
            raise Wrong(413, TOO_LONG)
        return int(length)

    def only(self, name: str) -> str:
        """The value of a header, or nothing if it is missing or comes twice."""
        values = self.headers.get_all(name, [])
        return values[0] if len(values) == 1 else ""

    def read_content(self, length: int) -> object:
        try:
            content = self.rfile.read(length)
        except OSError:  # Nothing came for a while, or the sender is gone.
            raise Wrong(400, WRONG_JSON) from None
        try:
            if len(content) < length:
                raise ValueError
            return json.loads(content.decode("utf-8"))
        except (ValueError, RecursionError):
            raise Wrong(400, WRONG_JSON) from None

    # Who it is

    def number(self) -> str:
        """The number in the cookie, or nothing."""
        pairs = [pair.partition("=") for pair in self.only("Cookie").split(";")]
        found = [value.strip() for name, _, value in pairs if name.strip() == COOKIE]
        return found[0] if len(found) == 1 else ""

    def who(self) -> str | None:
        return self.server.door.who(self.number())

    # The addresses

    def me(self) -> dict:
        return {"name": self.who()}

    def loans(self) -> dict:
        return on_loan(self.server.database)

    def sign_in(self, fields: object) -> dict:
        if not has_only(fields, {"name": str, "password": str}):
            raise Wrong(400, SIGN_IN_FIELDS)
        try:
            name, number = self.server.door.sign_in(**fields, old=self.number())
        except Pause as pause:
            self.extra = (("Retry-After", str(pause.seconds)),)
            raise
        self.extra = (("Set-Cookie", make_cookie(number, SESSION_SECONDS)),)
        return {"name": name}

    def sign_out(self, fields: object) -> dict:
        if not has_only(fields, {}):
            raise Wrong(400, SIGN_OUT_FIELDS)
        self.server.door.sign_out(self.number())
        self.extra = (("Set-Cookie", make_cookie("", 0)),)
        return {"name": None}

    def give_back(self, fields: object) -> dict:
        if not has_only(fields, {"loan": int}) or not 1 <= fields["loan"] <= LAST_LOAN:
            raise Wrong(400, RETURN_FIELDS)
        return give_back(self.server.database, fields["loan"])

    # The answers

    def refuse(self, status: int, sentence: str) -> None:
        if status == 405 and self.takes_post():
            sentence = ONLY_POST
        super().refuse(status, sentence)

    def send_header(self, name: str, value: str) -> None:
        if name == "Allow" and self.takes_post():
            value = "POST"
        super().send_header(name, value)

    def takes_post(self) -> bool:
        return self.path.partition("?")[0] in CHANGING

    def end_headers(self) -> None:
        for name, value in self.extra:
            self.send_header(name, value)
        super().end_headers()


# Which addresses there are, and which ones work without a sign-in. One that is missing
# in the last line is only for the staff.
READING = {"/api/me": Handler.me, "/api/loans": Handler.loans}
CHANGING = {
    "/api/sign-in": Handler.sign_in,
    "/api/sign-out": Handler.sign_out,
    "/api/return": Handler.give_back,
}
OPEN_TO_ALL = {"/api/me", "/api/sign-in", "/api/sign-out"}


def as_answer(value: dict) -> tuple[str, bytes]:
    return "application/json", page.as_json(value)


def has_only(fields: object, kinds: dict[str, type]) -> bool:
    """All these fields and no others. True counts as a number for isinstance()."""
    return (
        isinstance(fields, dict)
        and fields.keys() == kinds.keys()
        and all(type(fields[name]) is kind for name, kind in kinds.items())
    )


def make_page() -> bytes:
    """The old page with the part for the staff. Its own file stays as it is."""
    html = (page.HERE / "page.html").read_text(encoding="utf-8")
    part = (HERE / "staff.html").read_text(encoding="utf-8")
    for marker, new in (("  </head>\n", HEAD_LINES), ("    </main>\n", part)):
        if html.count(marker) != 1:
            raise library.Refused(
                f"{marker.strip()} must be in page.html exactly once, on its own line"
            )
        html = html.replace(marker, new + marker)
    return html.encode()


class Server(page.Server):
    def __init__(self, port: int, database: Path, door: Door, html: bytes):
        self.door, self.page = door, html
        super().__init__(port, database)
        # The old one names its own handler. Nothing is answered before serve_forever().
        self.RequestHandlerClass = Handler


def open_server(port: int, database: Path, door: Door) -> Server:
    """It listens, but answers only after serve_forever(). Port 0 takes a free one."""
    html = make_page()
    try:
        return Server(port, database, door, html)
    except OSError as problem:
        raise library.Refused(
            f"can't listen on port {port}: {problem.strerror}."
            " Choose another one with --port"
        ) from None


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="The made-up library with a sign-in, only for this computer."
    )
    parser.add_argument(
        "--port", type=int, default=PORT, help=f"{PORT} if you leave it out"
    )
    return parser


def main(arguments: list[str] | None = None) -> None:
    options = make_parser().parse_args(arguments)
    # A program that a script starts in the background can inherit "ignore Ctrl+C".
    signal.signal(signal.SIGINT, signal.default_int_handler)
    try:
        if not 0 <= options.port <= 65535:
            raise library.Refused(f"--port needs 0 to 65535, not {options.port}")
        door = Door(staff.read_key(), staff.read_staff())
        with tempfile.TemporaryDirectory(prefix="library-login-") as folder:
            database = Path(folder).resolve() / "library.db"
            library.run(database, page.LAST_DAY)
            with open_server(options.port, database, door) as server:
                address = f"http://{page.HOST}:{server.server_port}"
                print(
                    f"Open {address} in your browser. End it with Ctrl+C.", flush=True
                )
                server.serve_forever()
    except (library.Refused, staff.Refused, OSError, sqlite3.Error) as problem:
        sys.exit(f"Stopped: {problem}")
    except KeyboardInterrupt:
        print("The server has ended.")


if __name__ == "__main__":
    main()
