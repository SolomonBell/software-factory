"""Checks the example in examples/library-page, with real requests on this computer.

How the page looks and behaves was checked by hand in a browser."""

import ast
import http.client
import importlib.util
import json
import os
import re
import shlex
import shutil
import signal
import socket
import sqlite3
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
FOLDER = ROOT / "examples" / "library-page"
LIMIT = 30  # Seconds. Only a test that fails gets there.

spec = importlib.util.spec_from_file_location("library_page", FOLDER / "server.py")
page = importlib.util.module_from_spec(spec)
spec.loader.exec_module(page)
library = page.library

ALL = list(range(1, 13))
POLICY = (
    "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self';"
    " img-src data:; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
)


class Answer:
    def __init__(self, response):
        self.status, self.headers = response.status, response.headers
        self.body = response.read()

    def json(self):
        assert self.headers["Content-Type"] == "application/json"
        return json.loads(self.body)


@pytest.fixture(scope="module")
def server(tmp_path_factory):
    database = tmp_path_factory.mktemp("page") / "library.db"
    library.run(database, "2025-06-30")
    with pytest.MonkeyPatch.context() as patch, page.open_server(0, database) as server:
        # A slow computer may need longer for a large request. Each test hangs up.
        patch.setattr(page, "GOODBYE_SECONDS", LIMIT)
        # The usual half second between two looks would make the end slow.
        thread = threading.Thread(target=server.serve_forever, args=(0.01,))
        thread.start()
        yield server
        server.shutdown()
        thread.join(LIMIT)


@pytest.fixture
def ask(server):
    def ask(address, method="GET", hosts=None):
        """hosts replaces the right Host header by any number of others."""
        connection = http.client.HTTPConnection(*server.server_address, timeout=LIMIT)
        with closing(connection):
            connection.putrequest(method, address, skip_host=hosts is not None)
            for host in hosts or []:
                connection.putheader("Host", host)
            connection.endheaders()
            return Answer(connection.getresponse())

    return ask


@pytest.fixture
def send(server):
    def send(data):
        """Bytes that no proper program would send."""
        with socket.create_connection(server.server_address, timeout=LIMIT) as plain:
            plain.sendall(data)
            response = http.client.HTTPResponse(plain)
            response.begin()
            return Answer(response)

    return send


def ids(answer):
    return [book["id"] for book in answer["books"]]


# The books


def test_the_parts_give_every_book_once_and_in_order(ask):
    parts, address = [], "/api/books"
    while address:
        answer = ask(address).json()
        assert answer["found"] == 12
        parts.append(ids(answer))
        address = answer["next"] and f"/api/books?after={answer['next']}"
    assert parts == [[1, 2, 3, 4, 5], [6, 7, 8, 9, 10], [11, 12]]


def test_a_book_says_who_wrote_it_and_how_many_copies_there_are(ask):
    first = ask("/api/books").json()["books"][:4]
    assert first[1] == {
        "id": 2,
        "title": "The Cloud Who Hated Rain",
        "authors": ["René Marzipan", "Zoë Quillfeather"],
        "copies": 2,
    }
    assert first[3]["authors"] == [] and first[3]["copies"] == 1


@pytest.mark.parametrize(
    "search, found",
    [
        ("OYSTERBELL", [3, 10]),
        ("%C3%98ysterbell", [3, 10]),
        ("moon+knitting", [10]),  # The other way round than in the title.
        ("moon%20plumwit", [10]),  # One word is in the title, one is an author.
        ("marzipan", [2, 8]),
        ("zoe%CC%88", [1, 2]),  # The accent is a sign of its own here.
        ("++", [1, 2, 3, 4, 5]),
        ("", [1, 2, 3, 4, 5]),
        ("%C2%B4", []),  # A single accent.
        ("%25", []),
        ("_", []),
        ("'", []),
        ("%22", []),
        ("%00", []),
        ("%3Cscript%3E", []),
        ("x" * 100, []),
        ("%F0%9F%98%80" * 100, []),  # 100 emojis, which are 1200 characters here.
    ],
)
def test_the_search(ask, search, found):
    answer = ask(f"/api/books?search={search}")
    assert answer.status == 200
    assert ids(answer.json()) == found


def test_a_search_goes_on_in_the_next_part(ask):
    first = ask("/api/books?search=the").json()
    second = ask(f"/api/books?search=the&after={first['next']}").json()
    everything = ids(first) + ids(second)
    texts = [f"{title} {authors}".lower() for title, authors, _ in library.BOOKS]
    assert everything == [n for n, text in enumerate(texts, 1) if "the" in text]
    assert first["found"] == second["found"] == len(everything)


def test_there_is_no_next_part_after_the_last_book(ask, monkeypatch):
    assert ask("/api/books?after=7").json()["next"] is None  # Exactly 5 are left.
    assert ask("/api/books?after=6").json()["next"] == 11
    assert ask("/api/books?after=12").json() == {"found": 12, "books": [], "next": None}
    assert ask("/api/books?after=999999999").json()["books"] == []
    monkeypatch.setattr(page, "PART", 12)
    answer = ask("/api/books").json()
    assert (ids(answer), answer["next"]) == (ALL, None)


# The late ones


def test_the_late_ones_are_those_of_the_library(ask, server):
    with closing(sqlite3.connect(server.database)) as connection:
        due = library.late(connection, "2025-06-30")[0][2]
        assert due == "2025-06-14"
        for day in ("2025-01-01", "2025-04-15", due, "2025-06-15", "2025-06-30"):
            answer = ask(f"/api/late?day={day}").json()
            rows = [tuple(copy.values()) for copy in answer["late"]]
            assert answer["day"] == day
            assert rows == library.late(connection, day)
            # On the last allowed day itself, the copy isn't late yet.
            copies = [copy["copy"] for copy in answer["late"] if copy["due"] == due]
            assert copies == ([9] if day > due else [])
    assert ask("/api/late?day=2025-01-01").json()["late"] == []


# Wrong input

BOOK_FIELDS = "Only these fields are allowed, each once: search, after."
DAY_FIELDS = "Only these fields are allowed, each once: day."


@pytest.mark.parametrize(
    "address, status, sentence",
    [
        ("/api/books?search=" + "x" * 101, 400, page.LONG_SEARCH),
        ("/api/books?after=-1", 400, page.WRONG_AFTER),
        ("/api/books?after=", 400, page.WRONG_AFTER),
        ("/api/books?after=1.5", 400, page.WRONG_AFTER),
        ("/api/books?after=5%0A", 400, page.WRONG_AFTER),
        ("/api/books?after=1000000000", 400, page.WRONG_AFTER),
        ("/api/books?after=" + "9" * 5000, 400, page.WRONG_AFTER),
        ("/api/books?after=%C2%B2", 400, page.WRONG_AFTER),  # A small raised 2.
        ("/api/late", 400, page.WRONG_DAY),
        ("/api/late?day=", 400, page.WRONG_DAY),
        ("/api/late?day=2025-02-30", 400, page.WRONG_DAY),
        ("/api/late?day=2025-6-3", 400, page.WRONG_DAY),
        ("/api/late?day=20250630", 400, page.WRONG_DAY),
        ("/api/late?day=2025-06-30%00", 400, page.WRONG_DAY),
        ("/api/late?day=9999-12-31", 400, page.OTHER_DAY),
        ("/api/late?day=2024-12-31", 400, page.OTHER_DAY),
        ("/api/late?day=2025-07-01", 400, page.OTHER_DAY),
        ("/api/books?part=100", 400, BOOK_FIELDS),
        ("/api/books?search=a&search=b", 400, BOOK_FIELDS),
        ("/api/late?day=2025-06-30&search=a", 400, DAY_FIELDS),
        ("/api/books?search=%ff", 400, page.WRONG_QUERY),
        ("/api/books?" + "&".join("abcdefghijk"), 400, page.WRONG_QUERY),
        ("/api", 404, page.NOTHING_HERE),
        ("/api/books/", 404, page.NOTHING_HERE),
        ("/server.py", 404, page.NOTHING_HERE),
        ("/../server.py", 404, page.NOTHING_HERE),
        ("/%2e%2e/library/library.py", 404, page.NOTHING_HERE),
        ("/" + "x" * 70_000, 414, page.WRONG_REQUEST),
    ],
)
def test_wrong_input_gets_a_clear_answer(ask, capfd, address, status, sentence):
    answer = ask(address)
    assert answer.status == status
    assert answer.json() == {"error": sentence}
    assert answer.headers["Content-Security-Policy"] == POLICY
    assert capfd.readouterr() == ("", "")


@pytest.mark.parametrize("method", ["POST", "PUT", "DELETE", "OPTIONS", "BREW"])
def test_only_reading_works(ask, method):
    answer = ask("/api/books", method)
    assert (answer.status, answer.headers["Allow"]) == (405, "GET, HEAD")
    assert answer.json() == {"error": page.WRONG_METHOD}


@pytest.mark.parametrize(
    "data, status, sentence",
    [
        (b"nonsense\r\n\r\n", 400, page.WRONG_REQUEST),
        (b"GET / HTTP/9.9\r\n\r\n", 505, page.WRONG_REQUEST),
        (b"GET / HTTP/1.1\r\nA: " + b"x" * 70_000, 431, page.WRONG_REQUEST),
        (b"GET / HTTP/1.1\r\n" + b"A: b\r\n" * 200, 431, page.WRONG_REQUEST),
        (b"GET /\r\n\r\n", 400, page.WRONG_REQUEST),
        # An address that urllib can't take apart.
        (b"GET http://[ HTTP/1.1\r\nHost: localhost\r\n\r\n", 404, page.NOTHING_HERE),
        # Letters that aren't written with % signs.
        (
            b"GET /api/books?search=\xc3\xa9 HTTP/1.1\r\nHost: localhost\r\n\r\n",
            400,
            page.WRONG_QUERY,
        ),
    ],
)
def test_a_broken_request_gets_an_answer_too(send, data, status, sentence):
    answer = send(data)
    assert (answer.status, answer.json()) == (status, {"error": sentence})
    assert answer.headers["Content-Security-Policy"] == POLICY


def test_a_large_upload_still_gets_its_answer(send):
    head = b"POST /api/books HTTP/1.1\r\nHost: localhost\r\n"
    data = b"Content-Length: 300000\r\n\r\n" + b"x" * 300_000
    assert send(head + data).status == 405


def test_somebody_who_connects_and_says_nothing_is_let_go(server, monkeypatch):
    monkeypatch.setattr(page.Handler, "timeout", 0.05)
    with socket.create_connection(server.server_address, timeout=LIMIT) as silent:
        assert silent.recv(1) == b""


def test_a_mistake_in_the_program_shows_only_in_its_window(ask, monkeypatch, capfd):
    def broken(*_):
        raise RuntimeError("secret word")

    monkeypatch.setattr(library, "late", broken)
    answer = ask("/api/late?day=2025-06-30")
    assert (answer.status, answer.json()) == (500, {"error": page.OWN_MISTAKE})
    assert "secret word" in capfd.readouterr().err


# Many at once, and other ways to ask


def test_many_at_once_get_the_right_answers(ask):
    addresses = ["/api/books?after=5", "/api/late?day=2025-06-30"] * 50
    right = [ask(address).body for address in addresses[:2]] * 50
    with ThreadPoolExecutor(20) as pool:
        assert [answer.body for answer in pool.map(ask, addresses)] == right


@pytest.mark.parametrize("address, status", [("/", 200), ("/api/late", 400)])
def test_head_gives_the_headers_without_the_content(ask, address, status):
    answer, whole = ask(address, "HEAD"), ask(address)
    assert (answer.status, answer.body) == (status, b"")
    assert int(answer.headers["Content-Length"]) == len(whole.body) > 0


def test_the_database_is_only_opened_for_reading(ask, monkeypatch, capfd):
    def write(connection, day):
        connection.execute("DELETE FROM loans")

    monkeypatch.setattr(library, "late", write)
    assert ask("/api/late?day=2025-06-30").status == 500
    assert "readonly database" in capfd.readouterr().err


# Other websites and other computers


@pytest.mark.parametrize("address", ["/", "/page.js", "/api/books"])
@pytest.mark.parametrize(
    "hosts",
    [
        [],
        ["evil.example"],
        ["127.0.0.1.evil.example"],
        ["localhost:5213@evil.example"],
        ["localhost", "localhost"],
    ],
)
def test_another_website_can_not_use_its_name_for_this_server(ask, address, hosts):
    answer = ask(address, hosts=hosts)
    assert (answer.status, answer.json()) == (403, {"error": page.WRONG_HOST})


def test_both_names_of_this_computer_work_and_no_website_may_read_along(ask, server):
    for host in ("localhost", f"localhost:{server.server_port}", "127.0.0.1"):
        for address in ("/", "/api/books"):
            answer = ask(address, hosts=[host])
            assert answer.status == 200
            assert "Access-Control-Allow-Origin" not in answer.headers
            assert answer.headers["Cross-Origin-Resource-Policy"] == "same-origin"


@pytest.mark.parametrize(
    "address, name, kind",
    [
        ("/", "page.html", "text/html"),
        ("/?search=a&day=b&other=c", "page.html", "text/html"),
        ("/page.css", "page.css", "text/css"),
        ("/page.js", "page.js", "text/javascript"),
    ],
)
def test_the_page_comes_with_a_policy_and_loads_nothing_from_elsewhere(
    ask, address, name, kind
):
    answer = ask(address)
    assert answer.status == 200
    assert answer.headers["Content-Type"] == f"{kind}; charset=utf-8"
    assert answer.headers["Content-Security-Policy"] == POLICY
    assert answer.headers["X-Content-Type-Options"] == "nosniff"
    assert answer.body == (FOLDER / name).read_bytes()
    assert not re.search(r"https?:|//\w|@import|url\(", answer.body.decode())


def test_the_page_never_makes_html_out_of_text():
    script = (FOLDER / "page.js").read_text(encoding="utf-8")
    for danger in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write"):
        assert danger not in script
    html = (FOLDER / "page.html").read_text(encoding="utf-8")
    assert not re.search(r"<style|\sstyle=|\son\w+=|<script(?![^>]* src=)", html)


def test_the_fields_of_the_page_fit_the_server():
    html = (FOLDER / "page.html").read_text(encoding="utf-8")
    fields = {
        attributes["name"]: attributes
        for tag in re.findall(r"<input [^>]*>", html)
        for attributes in [dict(re.findall(r'(\w+)="([^"]*)"', tag))]
    }
    assert fields["search"]["maxlength"] == str(page.LONGEST_SEARCH)
    day = fields["day"]
    limits = (page.FIRST_DAY, page.LAST_DAY, page.LAST_DAY)
    assert (day["min"], day["max"], day["value"]) == limits
    for name, field in fields.items():
        assert field["id"] == name and f'<label for="{name}">' in html


# The real program, as in a terminal


@pytest.mark.skipif(os.name == "nt", reason="Windows can't send Ctrl+C to one program")
def test_the_program_makes_its_own_copy_and_leaves_nothing_behind(tmp_path):
    other = tmp_path / "library"
    other.mkdir()
    shutil.copy(ROOT / "examples" / "library" / "library.py", other)
    before = (other / "library.py").read_bytes()
    mine = tmp_path / "library-page"
    shutil.copytree(FOLDER, mine, ignore=shutil.ignore_patterns("__pycache__"))
    temporary = tmp_path / "temporary"
    temporary.mkdir()
    env = {**os.environ, "TMPDIR": str(temporary)}
    env.pop("PYTHONDONTWRITEBYTECODE", None)
    with subprocess.Popen(
        [sys.executable, str(mine / "server.py"), "--port", "0"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=env,
    ) as process:
        too_late = threading.Timer(LIMIT, process.kill)
        too_late.start()
        try:
            line = process.stdout.readline()
            found = re.fullmatch(
                r"Open http://127\.0\.0\.1:(\d+) in your browser\."
                r" End it with Ctrl\+C\.\n",
                line,
            )
            assert found, line
            connection = http.client.HTTPConnection(
                "127.0.0.1", int(found[1]), timeout=LIMIT
            )
            with closing(connection):
                connection.request("GET", "/api/books")
                assert Answer(connection.getresponse()).json()["found"] == 12
            assert len(list(temporary.glob("*/library.db"))) == 1
            process.send_signal(signal.SIGINT)
            out, err = process.communicate(timeout=LIMIT)
        finally:
            too_late.cancel()
            process.kill()
    assert (process.returncode, out, err) == (0, "The server has ended.\n", "")
    assert [path.name for path in other.iterdir()] == ["library.py"]
    assert (other / "library.py").read_bytes() == before
    assert list(temporary.iterdir()) == []


def stopped(*arguments):
    with pytest.raises(SystemExit) as stop:
        page.main(list(map(str, arguments)))
    return stop.value.code


def test_a_port_that_does_not_work_gets_a_clear_sentence(server):
    text = stopped("--port", server.server_port)
    assert text.startswith(f"Stopped: can't listen on port {server.server_port}: ")
    assert text.endswith("Choose another one with --port")
    for port in (-1, 65536):
        text = f"Stopped: --port needs 0 to 65535, not {port}"
        assert stopped("--port", port) == text


def test_only_this_computer_can_reach_the_server(server, capsys):
    assert server.socket.getsockname() == ("127.0.0.1", server.server_port)
    assert stopped("--help") == 0
    options = set(re.findall(r"--\w+", capsys.readouterr().out))
    assert options == {"--help", "--port"}


def test_only_pythons_own_modules_are_used():
    tree = ast.parse((FOLDER / "server.py").read_text(encoding="utf-8"))
    used = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            used |= {name.name.partition(".")[0] for name in node.names}
        elif isinstance(node, ast.ImportFrom):
            used.add(node.module.partition(".")[0])
    assert "http" in used
    assert used <= sys.stdlib_module_names


# What a reader sees


def readme():
    return (FOLDER / "README.md").read_text(encoding="utf-8")


def test_the_examples_in_the_readme_are_the_real_answers(ask):
    examples = re.findall(
        r"answer to\s`([^`]+)`(?: has the status (\d+))?:\n\n```json\n(.*?)\n```",
        readme(),
        re.S,
    )
    assert len(examples) == 3 == readme().count("```json")
    assert {address.partition("?")[0] for address, _, _ in examples} == set(
        page.QUESTIONS
    )
    for address, status, text in examples:
        answer = ask(address)
        assert answer.status == int(status or 200)
        assert answer.json() == json.loads(text)


def test_the_readme_names_the_limits_and_every_error():
    text = " ".join(readme().split())
    for limit in (
        f"at most {page.PART} in one answer",
        f"at most {page.LONGEST_SEARCH} characters",
        f"from {page.FIRST_DAY} to {page.LAST_DAY}",
        f"more than {page.MOST_FIELDS}",
        f"127.0.0.1:{page.PORT}",
    ):
        assert limit in text, limit
    table = dict.fromkeys(re.findall(r"^\| \d.*\| `(.+?)`", readme(), re.M))
    assert set(table) == {
        page.LONG_SEARCH,
        page.WRONG_AFTER,
        page.WRONG_DAY,
        page.OTHER_DAY,
        BOOK_FIELDS,
        page.WRONG_QUERY,
        page.WRONG_HOST,
        page.NOTHING_HERE,
        page.WRONG_METHOD,
        page.WRONG_REQUEST,
        page.OWN_MISTAKE,
    }


def test_the_commands_in_the_readme_are_understood():
    commands = re.findall(r"^ *```sh\n(.*?)\n *```$", readme(), re.M | re.S)
    ports = []
    for python, path, *arguments in map(shlex.split, commands):
        assert python == "python" and ROOT / path == FOLDER / "server.py"
        ports.append(page.make_parser().parse_args(arguments).port)
    assert ports == [page.PORT, 5300]


def test_the_example_is_linked_where_a_reader_looks_and_its_links_work():
    main = (ROOT / "README.md").read_text("utf-8")
    assert "(examples/library-page/README.md)" in main
    guide = (ROOT / "docs" / "using-it.md").read_text("utf-8")
    assert "(../examples/library-page)" in guide
    links = re.findall(r"\]\((?!https?:)([^)#]+)", readme())
    assert links
    for link in links:
        assert (FOLDER / link).exists(), link
