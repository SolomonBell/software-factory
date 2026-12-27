"""Puts the made-up library of ../library on a web page, only for this computer.

    python examples/library-page/server.py

GET /api/books?search=TEXT&after=ID    books, in parts of 5
GET /api/late?day=2025-06-30           copies that are late at the end of that day

Every error is {"error": "a sentence that says what to change"}. The README has an
example of each answer.
"""

import argparse
import importlib.util
import json
import re
import signal
import socket
import sqlite3
import sys
import tempfile
import time
import traceback
import unicodedata
from contextlib import closing, suppress
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qsl

HERE = Path(__file__).resolve().parent


def load_library():
    """The program that knows the database. Python must leave no folder next to it."""
    path = HERE.parent / "library" / "library.py"
    spec = importlib.util.spec_from_file_location("library_of_the_page", path)
    module = importlib.util.module_from_spec(spec)
    before, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = before
    return module


library = load_library()

HOST = "127.0.0.1"  # Only this computer can reach it. The README says why.
PORT = 5213
PART = 5  # Books in one answer.
LONGEST_SEARCH = 100  # Characters.
MOST_FIELDS = 10
GOODBYE_SECONDS = 1
FIRST_DAY, LAST_DAY = library.FIRST_DAY.isoformat(), library.LAST_DAY.isoformat()

# The addresses of the page. Nothing else is ever read from the disk for an answer.
FILES = {
    "/": ("page.html", "text/html; charset=utf-8"),
    "/page.css": ("page.css", "text/css; charset=utf-8"),
    "/page.js": ("page.js", "text/javascript; charset=utf-8"),
}
# These go with every answer. The policy lets the page load only from this server.
HEADERS = {
    "Content-Security-Policy": "default-src 'none'; script-src 'self';"
    " style-src 'self'; connect-src 'self'; img-src data:; base-uri 'none';"
    " form-action 'self'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Cache-Control": "no-store",
}
# A website can point its own name at this computer. Its requests carry that name.
OWN_NAME = re.compile(r"(127\.0\.0\.1|localhost)(:[0-9]+)?")

LONG_SEARCH = f"search can have at most {LONGEST_SEARCH} characters."
WRONG_AFTER = "after must be a whole number from 0 to 999999999."
WRONG_DAY = "day must be a real day, written like 2025-06-30."
OTHER_DAY = f"day must be from {FIRST_DAY} to {LAST_DAY}."
WRONG_FIELDS = "Only these fields are allowed, each once: {}."
WRONG_QUERY = "The part after the question mark can't be read."
WRONG_HOST = "This server only answers on 127.0.0.1 and localhost."
NOTHING_HERE = "There is nothing at this address."
WRONG_METHOD = "Only GET and HEAD work here."
WRONG_REQUEST = "The server can't read this request."
OWN_MISTAKE = "Something went wrong in the server. Its window says more."

COPIES = """
SELECT books.id, books.title, COUNT(copies.id)
FROM books
LEFT JOIN copies ON copies.book_id = books.id
GROUP BY books.id
ORDER BY books.id
"""


class Wrong(Exception):
    """The request can't be answered. Holds the status and the sentence."""


# The questions


def simple(text: str) -> str:
    """Without capitals and accents, so that oysterbell finds Øysterbell."""
    letters = unicodedata.normalize("NFKD", text.casefold())
    letters = "".join(c for c in letters if not unicodedata.combining(c))
    return letters.replace("ø", "o").strip()


def fits(words: list[str], title: str, authors: str) -> bool:
    text = simple(f"{title}\n{authors}")
    # A word can become empty, such as a single accent. It is in no book.
    return all(word and word in text for word in words)


def books(connection: sqlite3.Connection, fields: dict[str, str]) -> dict:
    search, after = fields.get("search", ""), fields.get("after", "0")
    if len(search) > LONGEST_SEARCH:
        raise Wrong(400, LONG_SEARCH)
    if not re.fullmatch("[0-9]{1,9}", after):
        raise Wrong(400, WRONG_AFTER)
    words = [simple(word) for word in search.split()]
    authors = library.joined_authors(connection)
    found = [
        {
            "id": book,
            "title": title,
            "authors": authors[book].split("; ") if authors[book] else [],
            "copies": copies,
        }
        for book, title, copies in connection.execute(COPIES)
        if fits(words, title, authors[book] or "")
    ]
    left = [book for book in found if book["id"] > int(after)]
    part = left[:PART]
    more = len(left) > PART
    return {
        "found": len(found),
        "books": part,
        "next": part[-1]["id"] if more else None,
    }


def late(connection: sqlite3.Connection, fields: dict[str, str]) -> dict:
    try:
        day = library.check_day(fields.get("day", ""))
    except library.Refused:
        raise Wrong(400, WRONG_DAY) from None
    if not FIRST_DAY <= day <= LAST_DAY:
        raise Wrong(400, OTHER_DAY)
    names = ("title", "copy", "due", "days_late")
    rows = library.late(connection, day)
    return {"day": day, "late": [dict(zip(names, row, strict=True)) for row in rows]}


# Each address with its question and the fields that it knows.
QUESTIONS = {
    "/api/books": (books, ("search", "after")),
    "/api/late": (late, ("day",)),
}


def read_fields(query: str, allowed: tuple[str, ...]) -> dict[str, str]:
    try:
        if not query.isascii():
            raise ValueError
        pairs = parse_qsl(
            query, keep_blank_values=True, errors="strict", max_num_fields=MOST_FIELDS
        )
    except ValueError:
        raise Wrong(400, WRONG_QUERY) from None
    fields = dict(pairs)
    if len(fields) < len(pairs) or not fields.keys() <= set(allowed):
        raise Wrong(400, WRONG_FIELDS.format(", ".join(allowed)))
    return fields


# The server


class Handler(BaseHTTPRequestHandler):
    timeout = 10  # Seconds of silence, until a connection is closed.

    def handle(self) -> None:
        # The page breaks off a request when it has a newer one.
        with suppress(ConnectionError):
            super().handle()

    def do_GET(self) -> None:
        try:
            kind, body = self.find()
        except Wrong as wrong:
            self.refuse(*wrong.args)
        except Exception:
            traceback.print_exc()
            self.refuse(500, OWN_MISTAKE)
        else:
            self.answer(200, kind, body)

    do_HEAD = do_GET

    def find(self) -> tuple[str, bytes]:
        """The type and the content of the answer."""
        if self.request_version == "HTTP/0.9":  # The oldest kind has no headers.
            raise Wrong(400, WRONG_REQUEST)
        hosts = self.headers.get_all("Host", [])
        if len(hosts) != 1 or not OWN_NAME.fullmatch(hosts[0]):
            raise Wrong(403, WRONG_HOST)
        address, _, query = self.path.partition("?")
        if address in FILES:
            name, kind = FILES[address]
            return kind, (HERE / name).read_bytes()
        if address not in QUESTIONS:
            raise Wrong(404, NOTHING_HERE)
        question, allowed = QUESTIONS[address]
        fields = read_fields(query, allowed)
        # One connection for each request, because threads must not share one.
        database = f"{self.server.database.as_uri()}?mode=ro"
        with closing(sqlite3.connect(database, uri=True)) as connection:
            return "application/json", as_json(question(connection, fields))

    def answer(self, status: int, kind: str, body: bytes) -> None:
        # Without this, a broken request would get no status and no headers.
        self.request_version = self.protocol_version
        self.send_response(status)
        for name, value in HEADERS.items():
            self.send_header(name, value)
        if status == 405:
            self.send_header("Allow", "GET, HEAD")
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def refuse(self, status: int, sentence: str) -> None:
        self.close_connection = True
        self.answer(status, "application/json", as_json({"error": sentence}))
        self.read_the_rest()

    def read_the_rest(self) -> None:
        """Closing with unread bytes would reset the connection, and the answer might
        never arrive. So what still comes is thrown away for a moment."""
        end = time.monotonic() + GOODBYE_SECONDS
        with suppress(OSError):
            self.connection.shutdown(socket.SHUT_WR)
            self.connection.settimeout(GOODBYE_SECONDS)
            while time.monotonic() < end and self.rfile.read1(65536):
                pass

    def send_error(self, code, message=None, explain=None) -> None:
        """What Python's server refuses by itself. It would answer with a page that
        repeats a part of the request."""
        if code == 501:  # It has no function for this method.
            self.refuse(405, WRONG_METHOD)
        else:
            self.refuse(code, WRONG_REQUEST)

    def log_message(self, *args) -> None:
        """Requests aren't written down."""


def as_json(value: dict) -> bytes:
    return json.dumps(value, ensure_ascii=False).encode()


class Server(ThreadingHTTPServer):
    request_queue_size = 100  # With the usual 5, many at once can wait a second.
    allow_reuse_port = False  # Two servers on one port would share the requests.

    def __init__(self, port: int, database: Path):
        self.database = database
        super().__init__((HOST, port), Handler)


def open_server(port: int, database: Path) -> Server:
    """It listens, but answers only after serve_forever(). Port 0 takes a free one."""
    try:
        return Server(port, database)
    except OSError as problem:
        raise library.Refused(
            f"can't listen on port {port}: {problem.strerror}."
            " Choose another one with --port"
        ) from None


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="The made-up library on a web page, only for this computer."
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
        with tempfile.TemporaryDirectory(prefix="library-page-") as folder:
            database = Path(folder).resolve() / "library.db"
            library.run(database, LAST_DAY)
            with open_server(options.port, database) as server:
                address = f"http://{HOST}:{server.server_port}"
                print(
                    f"Open {address} in your browser. End it with Ctrl+C.", flush=True
                )
                server.serve_forever()
    except (library.Refused, OSError, sqlite3.Error) as problem:
        sys.exit(f"Stopped: {problem}")
    except KeyboardInterrupt:
        print("The server has ended.")


if __name__ == "__main__":
    main()
