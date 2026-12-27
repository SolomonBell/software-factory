"""Checks the example in examples/library-login, with real requests on this computer.

How the page looks and behaves was checked by hand in a browser. All passwords and keys
are made up while the tests run."""

import ast
import http.client
import importlib.util
import json
import os
import re
import secrets
import select
import shlex
import shutil
import signal
import sqlite3
import stat
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

import pytest

from software_factory.secrets import in_text

ROOT = Path(__file__).parents[1]
EXAMPLES = ROOT / "examples"
FOLDER = EXAMPLES / "library-login"
LIMIT = 30  # Seconds. Only a test that fails gets there.
CHEAP = {"n": 2, "r": 1, "p": 1}
REAL_NAME = "Nora"

spec = importlib.util.spec_from_file_location("library_login", FOLDER / "server.py")
login = importlib.util.module_from_spec(spec)
spec.loader.exec_module(login)
page, staff, library = login.page, login.staff, login.library
REAL_COST = dict(staff.SCRYPT)


class Answer:
    def __init__(self, response):
        self.status, self.headers = response.status, response.headers
        self.body = response.read()

    def json(self):
        assert self.headers["Content-Type"] == "application/json"
        return json.loads(self.body)

    def cookie(self):
        return self.headers["Set-Cookie"].partition(";")[0]


class Clock:
    now = 1000.0

    def __call__(self):
        return self.now


class Site:
    """A running server, with everything that a test needs to talk to it."""

    def __init__(self, server, password, clock):
        self.server, self.password, self.clock = server, password, clock
        self.origin = f"http://127.0.0.1:{server.server_port}"

    def ask(self, address, method="GET", content=None, cookie=None, **headers):
        """A name such as content_type changes a header, and None leaves it out."""
        if method == "POST":
            data = content if isinstance(content, bytes) else json.dumps(content)
            usual = {
                "origin": self.origin,
                "content_type": "application/json",
                "content_length": str(len(data)),
            }
        else:
            data, usual = b"", {}
        usual["host"] = self.origin.removeprefix("http://")
        headers = {**usual, "cookie": cookie, **headers}
        connection = http.client.HTTPConnection(
            *self.server.server_address, timeout=LIMIT
        )
        with closing(connection):
            connection.putrequest(
                method, address, skip_host=True, skip_accept_encoding=True
            )
            for name, value in headers.items():
                if value is not None:
                    connection.putheader(name.replace("_", "-"), value)
            connection.endheaders(data.encode() if isinstance(data, str) else data)
            return Answer(connection.getresponse())

    def try_in(self, name=REAL_NAME, password=None, **more):
        fields = {"name": name, "password": password or self.password}
        return self.ask("/api/sign-in", "POST", fields, **more)

    def sign_in(self, **more):
        answer = self.try_in(**more)
        assert answer.status == 200
        return answer.cookie()

    def give_back(self, loan, cookie, **more):
        return self.ask("/api/return", "POST", {"loan": loan}, cookie, **more)

    def loans(self):
        with closing(sqlite3.connect(self.server.database)) as connection:
            return connection.execute("SELECT * FROM loans ORDER BY id").fetchall()

    def open_loans(self):
        return [row[0] for row in self.loans() if row[-1] is None]


@pytest.fixture(autouse=True)
def data(monkeypatch, tmp_path):
    """No test uses the real folder, the real cost or a real key."""
    monkeypatch.setattr(staff, "DATA", tmp_path / "data")
    monkeypatch.setattr(staff, "SCRYPT", CHEAP)
    monkeypatch.delenv(staff.KEY_NAME, raising=False)
    return tmp_path / "data"


@pytest.fixture(scope="module")
def full_library(tmp_path_factory):
    database = tmp_path_factory.mktemp("login") / "library.db"
    library.run(database, page.LAST_DAY)
    return database


def make_person(name, password, key):
    salt = secrets.token_bytes(staff.SALT_BYTES)
    return staff.Person(name, salt, staff.hashed(password, salt, key))


@pytest.fixture
def site(full_library, tmp_path, monkeypatch):
    database = shutil.copy(full_library, tmp_path / "library.db")
    # A slow computer may need longer for a large request. Each test hangs up.
    monkeypatch.setattr(page, "GOODBYE_SECONDS", LIMIT)
    clock = Clock()
    monkeypatch.setattr(login, "clock", clock)
    key, password = secrets.token_bytes(32), secrets.token_urlsafe(16)
    people = {staff.simple(REAL_NAME): make_person(REAL_NAME, password, key)}
    with login.open_server(0, database, login.Door(key, people)) as server:
        thread = threading.Thread(target=server.serve_forever, args=(0.01,))
        thread.start()
        yield Site(server, password, clock)
        server.shutdown()
        thread.join(LIMIT)


# Without a sign-in


def test_the_old_page_works_as_before(site):
    door = page.open_server(0, site.server.database)
    with door as old:
        thread = threading.Thread(target=old.serve_forever, args=(0.01,))
        thread.start()
        before = Site(old, None, None)
        for address, method in [
            ("/page.css", "GET"),
            ("/page.js", "GET"),
            ("/api/books", "GET"),
            ("/api/books?search=moon", "GET"),
            ("/api/books?after=x", "GET"),
            ("/api/late?day=2025-06-30", "GET"),
            ("/api/late", "HEAD"),
            ("/nothing", "GET"),
            ("/staff.py", "GET"),
            ("/api/books", "PUT"),
            ("/api/books", "POST"),
            ("/", "POST"),
        ]:
            answers = [each.ask(address, method) for each in (before, site)]
            seen = []
            for answer in answers:
                del answer.headers["Date"]
                seen.append((answer.status, answer.headers.items(), answer.body))
            assert seen[0] == seen[1], address
        old.shutdown()
        thread.join(LIMIT)


def test_the_page_is_the_old_one_with_a_part_for_the_staff(site):
    answer = site.ask("/?search=a")
    html = answer.body.decode()
    part = (FOLDER / "staff.html").read_text("utf-8")
    old = (EXAMPLES / "library-page" / "page.html").read_text("utf-8")
    assert html.replace(part, "").replace(login.HEAD_LINES, "") == old != html
    assert html.index(part) < html.index("</main>")
    assert (
        answer.headers["Content-Security-Policy"]
        == page.HEADERS["Content-Security-Policy"]
    )
    for name, kind in [("staff.css", "css"), ("staff.js", "javascript")]:
        assert f'"/{name}"' in login.HEAD_LINES
        answer = site.ask(f"/{name}")
        assert answer.body == (FOLDER / name).read_bytes()
        assert answer.headers["Content-Type"] == f"text/{kind}; charset=utf-8"


def test_an_old_page_that_changed_stops_the_server(tmp_path, monkeypatch):
    (tmp_path / "page.html").write_text("<main></main>")
    monkeypatch.setattr(page, "HERE", tmp_path)
    with pytest.raises(library.Refused, match="exactly once"):
        login.make_page()


def test_without_a_sign_in_the_server_refuses_everything_of_the_staff(site):
    before = site.loans()
    assert site.ask("/api/me").json() == {"name": None}
    forged = f"{login.COOKIE}={secrets.token_urlsafe(32)}"
    for cookie in (None, forged, f"{login.COOKIE}=", "é=ü; ;", "other=1"):
        for answer in (
            site.ask("/api/loans", cookie=cookie),
            site.give_back(site.open_loans()[0], cookie),
        ):
            assert answer.status == 401
            assert answer.json() == {"error": login.SIGN_IN_FIRST}
    assert site.loans() == before


def test_every_address_without_a_rule_is_only_for_the_staff(site, monkeypatch):
    """Somebody who adds an address and forgets the rule must not open it to all."""
    assert set(login.OPEN_TO_ALL) == {"/api/me", "/api/sign-in", "/api/sign-out"}
    monkeypatch.setitem(login.READING, "/api/new", lambda handler: {"new": 1})
    assert site.ask("/api/new").status == 401
    assert site.ask("/api/new", cookie=site.sign_in()).json() == {"new": 1}


# Returning a book


def test_a_signed_in_person_returns_a_book_once(site):
    cookie = site.sign_in()
    assert site.ask("/api/me", cookie=cookie).json() == {"name": REAL_NAME}
    before = {row[0]: row for row in site.loans()}
    late = site.ask("/api/late?day=2025-06-30").json()["late"]
    listed = site.ask("/api/loans", cookie=cookie).json()["loans"]
    assert {loan["loan"] for loan in listed} == set(site.open_loans())
    first = listed[0]
    assert set(first) == {"loan", "title", "copy", "due"}  # Never the member.
    assert (first["title"], first["copy"]) == (late[0]["title"], late[0]["copy"])

    answer = site.give_back(first["loan"], cookie)
    assert (answer.status, answer.json()) == (
        200,
        {"loan": first["loan"], "returned_on": "2025-06-30"},
    )
    assert site.ask("/api/late?day=2025-06-30").json()["late"] == late[1:]
    assert site.ask("/api/loans", cookie=cookie).json()["loans"] == listed[1:]
    after = {row[0]: row for row in site.loans()}
    changed = [number for number in before if before[number] != after[number]]
    assert changed == [first["loan"]]

    again = site.give_back(first["loan"], cookie)
    assert (again.status, again.json()) == (409, {"error": login.RETURNED_ALREADY})
    unknown = site.give_back(login.LAST_LOAN, cookie)
    assert (unknown.status, unknown.json()) == (404, {"error": login.NO_LOAN})
    assert {row[0]: row for row in site.loans()} == after


def test_many_at_once_return_a_book_only_once(site):
    cookie, loan = site.sign_in(), site.open_loans()[0]
    with ThreadPoolExecutor(20) as pool:
        answers = pool.map(lambda _: site.give_back(loan, cookie).status, range(20))
        assert sorted(answers) == [200] + [409] * 19


# How long a sign-in lasts


def test_a_sign_in_ends_after_its_time_and_not_before(site):
    cookie = site.sign_in()
    site.clock.now += login.SESSION_SECONDS - 1
    assert site.ask("/api/loans", cookie=cookie).status == 200
    site.clock.now += 1  # Using it hasn't made it longer.
    assert site.ask("/api/loans", cookie=cookie).status == 401
    assert site.give_back(site.open_loans()[0], cookie).status == 401
    assert site.ask("/api/me", cookie=cookie).json() == {"name": None}
    site.sign_in()
    assert len(site.server.door.sessions) == 1  # The old one was thrown away.


def test_signing_out_ends_it_on_the_server(site):
    cookie, other = site.sign_in(), site.sign_in()
    answer = site.ask("/api/sign-out", "POST", {}, cookie)
    assert (answer.status, answer.json()) == (200, {"name": None})
    assert answer.headers["Set-Cookie"].startswith(f"{login.COOKIE}=; ")
    assert "Max-Age=0" in answer.headers["Set-Cookie"]
    assert site.ask("/api/loans", cookie=cookie).status == 401  # A copy of it.
    assert site.ask("/api/loans", cookie=other).status == 200  # Another browser.
    assert site.ask("/api/sign-out", "POST", {}).status == 200


def test_each_sign_in_gets_a_new_number_and_ends_the_old_one(site):
    mine = f"{login.COOKIE}={'a' * 43}"  # Nobody can choose the number.
    first = site.sign_in(cookie=mine)
    second = site.sign_in(cookie=first)
    assert len({mine, first, second}) == 3
    codes = [site.ask("/api/loans", cookie=c).status for c in (mine, first, second)]
    assert codes == [401, 401, 200]
    number = second.partition("=")[2]
    assert len(number) == 43
    assert number not in repr(site.server.door.sessions)


# The cookie, and other websites


def test_the_cookie_is_kept_from_scripts_and_other_websites(site):
    answer = site.try_in()
    assert len(answer.headers.get_all("Set-Cookie")) == 1
    _, *marks = answer.headers["Set-Cookie"].split("; ")
    assert marks == ["HttpOnly", "SameSite=Strict", "Path=/", "Max-Age=1800"]
    assert answer.cookie().partition("=")[2] not in answer.body.decode()


@pytest.mark.parametrize(
    "headers, status, sentence",
    [
        ({"origin": "https://evil.example"}, 403, login.OTHER_WEBSITE),
        ({"origin": None}, 403, login.OTHER_WEBSITE),
        ({"origin": "null"}, 403, login.OTHER_WEBSITE),
        ({"origin": "http://127.0.0.1:1"}, 403, login.OTHER_WEBSITE),
        ({"origin": "http://localhost"}, 403, login.OTHER_WEBSITE),
        (
            {"host": "evil.example", "origin": "http://evil.example"},
            403,
            page.WRONG_HOST,
        ),
        ({"content_type": "text/plain"}, 415, login.ONLY_JSON),
        ({"content_type": "application/x-www-form-urlencoded"}, 415, login.ONLY_JSON),
        ({"content_type": None}, 415, login.ONLY_JSON),
        ({"content_length": None}, 411, login.NO_LENGTH),
        ({"content_length": "-1"}, 411, login.NO_LENGTH),
        ({"transfer_encoding": "chunked"}, 411, login.NO_LENGTH),
        ({"content_length": "4097"}, 413, login.TOO_LONG),
        ({"content_length": "9" * 5000}, 413, login.TOO_LONG),
    ],
)
def test_another_website_or_a_strange_request_can_not_return_a_book(
    site, headers, status, sentence
):
    cookie, before = site.sign_in(), site.loans()
    answer = site.give_back(site.open_loans()[0], cookie, **headers)
    assert (answer.status, answer.json()) == (status, {"error": sentence})
    assert site.loans() == before


def test_another_website_can_not_sign_in_or_out_and_reads_nothing(site):
    cookie, foreign = site.sign_in(), {"origin": "https://evil.example"}
    assert site.try_in(**foreign).status == 403
    assert site.ask("/api/sign-out", "POST", {}, cookie, **foreign).status == 403
    for address in ("/", "/staff.js", "/staff.css", "/api/me", "/api/loans"):
        answer = site.ask(address, cookie=cookie)
        assert answer.status == 200
        assert "Access-Control-Allow-Origin" not in answer.headers
        assert answer.headers["Cross-Origin-Resource-Policy"] == "same-origin"
        assert site.ask(address, cookie=cookie, host="evil.example").status == 403


@pytest.mark.parametrize("method", ["GET", "HEAD", "PUT", "DELETE"])
def test_changes_work_only_with_post(site, method):
    cookie = site.sign_in()
    for address in login.CHANGING:
        answer = site.ask(address, method, cookie=cookie)
        assert (answer.status, answer.headers["Allow"]) == (405, "POST")
        if method != "HEAD":
            assert answer.json() == {"error": login.ONLY_POST}
    assert site.ask("/api/loans", "POST", {}, cookie).headers["Allow"] == "GET, HEAD"


@pytest.mark.parametrize(
    "address, content, sentence",
    [
        ("/api/return", b"", login.WRONG_JSON),
        ("/api/return", b'{"loan": 1', login.WRONG_JSON),
        ("/api/return", b'{"loan": "\xff"}', login.WRONG_JSON),
        ("/api/return", '{"loan": 1}'.encode("utf-16"), login.WRONG_JSON),
        ("/api/return", b"[" * 4096, login.WRONG_JSON),
        ("/api/return", None, login.RETURN_FIELDS),
        ("/api/return", [1], login.RETURN_FIELDS),
        ("/api/return", {}, login.RETURN_FIELDS),
        ("/api/return", {"loan": True}, login.RETURN_FIELDS),
        ("/api/return", {"loan": "1"}, login.RETURN_FIELDS),
        ("/api/return", {"loan": 1.0}, login.RETURN_FIELDS),
        ("/api/return", {"loan": 0}, login.RETURN_FIELDS),
        ("/api/return", {"loan": 10**30}, login.RETURN_FIELDS),
        ("/api/return", {"loan": 1, "returned_on": "x"}, login.RETURN_FIELDS),
        ("/api/return?loan=1", {"loan": 1}, login.NO_FIELDS),
        ("/api/sign-in", {"name": "a"}, login.SIGN_IN_FIELDS),
        ("/api/sign-in", {"name": "a", "password": 1}, login.SIGN_IN_FIELDS),
        ("/api/sign-in", {"name": None, "password": "a"}, login.SIGN_IN_FIELDS),
        ("/api/sign-out", {"name": "a"}, login.SIGN_OUT_FIELDS),
    ],
)
def test_wrong_content_gets_a_clear_answer(site, capfd, address, content, sentence):
    cookie, before = site.sign_in(), site.loans()
    answer = site.ask(address, "POST", content, cookie)
    assert (answer.status, answer.json()) == (400, {"error": sentence})
    assert site.loans() == before
    assert capfd.readouterr() == ("", "")


def test_somebody_who_never_sends_the_content_is_let_go(site, monkeypatch, capfd):
    monkeypatch.setattr(login.Handler, "timeout", 0.05)
    answer = site.ask("/api/sign-out", "POST", {}, content_length="100")
    assert (answer.status, answer.json()) == (400, {"error": login.WRONG_JSON})
    assert capfd.readouterr() == ("", "")


# Wrong names and passwords


def test_a_wrong_name_and_a_wrong_password_look_the_same(site, monkeypatch):
    costs = []
    real = staff.hashlib.scrypt

    def scrypt(password, *, salt, **cost):
        costs.append((len(password), len(salt), cost))
        return real(password, salt=salt, **cost)

    monkeypatch.setattr(staff.hashlib, "scrypt", scrypt)
    seen = []
    for name, password in [(REAL_NAME, "wrong"), ("Nobody", "wrong")]:
        answer = site.try_in(name, password)
        del answer.headers["Date"]
        seen.append((answer.status, answer.headers.items(), answer.body))
    # The time was also measured by hand. Counting the work is steadier than a clock.
    assert seen[0] == seen[1] and seen[0][0] == 401
    assert json.loads(seen[0][2]) == {"error": login.WRONG_SIGN_IN}
    assert len(costs) == 2 and costs[0] == costs[1]
    # The right password for somebody else, and signs that can't be written down.
    assert site.try_in("Nobody").status == 401
    assert site.try_in("\ud800", "\ud800").status == 401


def test_the_name_can_be_written_in_capitals_but_not_the_password(site):
    assert site.try_in(" NORA ").json() == {"name": REAL_NAME}
    assert site.try_in(password=site.password.swapcase()).status == 401


def test_after_several_wrong_tries_there_is_a_pause(site):
    cookie = site.sign_in()
    for number in range(login.MOST_TRIES):
        assert site.try_in(f"Person {number}", "wrong").status == 401
        site.clock.now += 1
        if number == 0:
            site.sign_in()  # This doesn't make the server forget the wrong tries.
    for name in (REAL_NAME, "Somebody else"):  # Also with the right password.
        answer = site.try_in(name)
        assert (answer.status, answer.json()) == (429, {"error": login.PAUSE})
        assert "Set-Cookie" not in answer.headers
        assert answer.headers["Retry-After"] == str(login.PAUSE_SECONDS - 5)
    assert site.ask("/api/loans", cookie=cookie).status == 200
    site.clock.now += login.PAUSE_SECONDS - 5
    site.sign_in()


def test_many_wrong_tries_at_once_do_not_pass_the_limit(site, monkeypatch):
    checked = []
    real = staff.is_right

    def is_right(*arguments):
        checked.append(1)
        time.sleep(0.005)  # So that all the others are there by then.
        return real(*arguments)

    monkeypatch.setattr(staff, "is_right", is_right)
    with ThreadPoolExecutor(20) as pool:
        codes = pool.map(lambda _: site.try_in(password="wrong").status, range(20))
        assert sorted(codes) == [401] * 5 + [429] * 15
    assert len(checked) == login.MOST_TRIES == 5


# The key and the accounts


def add(monkeypatch, name, *typed):
    """Adds somebody as if these texts were typed in a terminal."""
    answers = iter(typed)
    monkeypatch.setattr(staff.sys.stdin, "isatty", lambda: True, raising=False)
    monkeypatch.setattr(staff.getpass, "getpass", lambda _: next(answers))
    return staff.add(name)


def test_the_same_password_gives_two_hashes_and_is_not_saved(data, monkeypatch):
    staff.make_key()
    password = secrets.token_urlsafe(16)
    for name in ("Nora", "Émile"):
        assert password not in add(monkeypatch, name, password, password)
    text = (data / "staff.json").read_text("utf-8")
    assert password not in text
    rows = json.loads(text)
    assert [set(row) for row in rows] == [{"name", "salt", "hash"}] * 2
    assert len({row["salt"] for row in rows}) == len({row["hash"] for row in rows}) == 2
    people, key = staff.read_staff(), staff.read_key()
    assert set(people) == {"nora", "émile"}
    for person in people.values():
        assert staff.is_right(password, person, key)
        assert not staff.is_right(password + "x", person, key)
        assert not staff.is_right(password, person, key + b"x")
    assert sorted(path.name for path in data.iterdir()) == ["key", "staff.json"]
    if os.name != "nt":
        assert stat.S_IMODE(data.stat().st_mode) == 0o700
        for path in data.iterdir():
            assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_the_real_cost_is_high_and_works(monkeypatch):
    assert REAL_COST == {"n": 2**17, "r": 8, "p": 1, "maxmem": 256 * 1024 * 1024}
    monkeypatch.setattr(staff, "SCRYPT", REAL_COST)
    assert len(staff.hashed("made up", bytes(16), bytes(32))) == staff.HASH_BYTES


@pytest.mark.parametrize(
    "password, reason",
    [
        ("x7" * 7, "15 to 128"),
        ("x7" * 65, "15 to 128"),
        ("a" * 20, "just the name or one repeated"),
        ("Norah Quill NORAH QUILL", "just the name or one repeated"),
        ("Norah Quill!!!!!", "just the name or one repeated"),
        ("Correct Horse Battery Staple", "too many people"),
        ("abcdefghijklmnop", "too many people"),
        ("a good long one \udcff", "can't be read"),
    ],
)
def test_weak_passwords_are_refused(data, monkeypatch, password, reason):
    staff.make_key()
    with pytest.raises(staff.Refused, match=reason) as refused:
        add(monkeypatch, "Norah Quill", password, password)
    assert password not in str(refused.value)
    assert not (data / "staff.json").exists()


def test_words_emojis_and_128_characters_are_allowed(monkeypatch):
    staff.make_key()
    for number, password in enumerate(("🦉 🐌 " * 4, "a few plain words", "x7" * 64)):
        add(monkeypatch, f"Person {number}", password, password)
    assert len(staff.read_staff()) == 3


def test_a_wrong_name_or_a_typing_mistake_changes_nothing(data, monkeypatch):
    staff.make_key()
    password = secrets.token_urlsafe(16)
    add(monkeypatch, "Nora", password, password)
    before = (data / "staff.json").read_bytes()
    for name, typed, reason in [
        ("NORA", password, "exists already"),
        ("", password, "1 to 40"),
        ("x" * 41, password, "1 to 40"),
        ("a\nb", password, "1 to 40"),
        ("Emil", password + "x", "weren't the same"),
    ]:
        with pytest.raises(staff.Refused, match=reason):
            add(monkeypatch, name, password, typed)
    assert (data / "staff.json").read_bytes() == before


def test_a_terminal_that_shows_the_password_is_refused(monkeypatch):
    def shows(_):
        staff.warnings.warn("shown", staff.getpass.GetPassWarning, stacklevel=2)

    monkeypatch.setattr(staff.getpass, "getpass", shows)
    with pytest.raises(staff.Refused, match="can't hide"):
        staff.ask("Password: ")


def test_a_key_is_never_replaced_or_shown(data):
    said = staff.make_key()
    key = (data / "key").read_text().strip()
    assert len(key) == 43 and key not in said
    with pytest.raises(staff.Refused, match="never replaced"):
        staff.make_key()
    assert staff.read_key() == key.encode()


def stopped(program, *arguments):
    with pytest.raises(SystemExit) as stop:
        program.main(list(map(str, arguments)))
    return stop.value.code


def test_what_is_missing_or_broken_stops_the_server_before_it_opens_a_port(
    data, monkeypatch
):
    def never(*_):
        raise AssertionError("it went on")

    monkeypatch.setattr(login, "open_server", never)
    monkeypatch.setattr(library, "run", never)
    monkeypatch.setattr(login.signal, "signal", lambda *_: None)

    text = stopped(login)
    for part in (staff.KEY_NAME, str(data / "key"), f"{staff.COMMAND} key"):
        assert part in text
    assert stopped(staff, "add", "Nora") == text
    assert not data.exists()  # Neither of them makes a key by itself.

    for short in ("", "short-" + secrets.token_hex(4)):
        monkeypatch.setenv(staff.KEY_NAME, short)
        text = stopped(login)
        assert staff.KEY_NAME in text and "at least 32" in text
        assert not short or short not in text
    monkeypatch.setenv(staff.KEY_NAME, secrets.token_hex(16))
    text = stopped(login)
    assert str(data / "staff.json") in text and f"{staff.COMMAND} add NAME" in text

    data.mkdir()
    row = {"name": "Nora", "salt": "00" * 16, "hash": "00" * 32}
    for broken in (
        "{",
        "3",
        '["marker"]',
        json.dumps([row, row]),
        json.dumps([{**row, "hash": "marker"}]),
        json.dumps([{**row, "salt": ""}]),
        json.dumps([{**row, "name": 1}]),
    ):
        (data / "staff.json").write_text(broken)
        text = stopped(login)
        assert "staff.json is broken" in text and "marker" not in text
    (data / "staff.json").write_text("[]")
    assert "has no staff" in stopped(login)


# The real programs, as in a terminal


@pytest.fixture
def copy(tmp_path):
    """The three folders without anything that somebody made in them."""
    skip = shutil.ignore_patterns("__pycache__", "data")
    for name in ("library", "library-page", "library-login"):
        shutil.copytree(EXAMPLES / name, tmp_path / "copy" / name, ignore=skip)
    return tmp_path / "copy"


def files(folder):
    return {
        path.relative_to(folder): path.is_file() and path.read_bytes()
        for path in folder.rglob("*")
    }


@pytest.mark.skipif(os.name == "nt", reason="Windows has no pseudo-terminal")
def test_a_typed_password_does_not_show_up(copy):
    import pty

    program = copy / "library-login" / "staff.py"
    key, password = secrets.token_hex(16), secrets.token_urlsafe(16)
    command = [sys.executable, str(program), "add", "Nora"]
    env = {**os.environ, staff.KEY_NAME: key}
    done = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True,
                          text=True, env=env, timeout=LIMIT)  # fmt: skip
    assert done.returncode == 1 and "typed in a terminal" in done.stderr

    terminal, inside = pty.openpty()
    process = subprocess.Popen(
        command,
        stdin=inside,
        stdout=inside,
        stderr=inside,
        env=env,
        start_new_session=True,
    )
    os.close(inside)
    shown, typed, end = b"", 0, time.monotonic() + LIMIT
    try:
        while select.select([terminal], [], [], max(0, end - time.monotonic()))[0]:
            try:
                new = os.read(terminal, 1000)
            except OSError:  # Linux says the end like this.
                break
            if not new:
                break
            shown += new
            if typed < 2 and shown.count(b": ") > typed:
                os.write(terminal, password.encode() + b"\n")
                typed += 1
        code = process.wait(LIMIT)
    finally:
        os.close(terminal)
        process.kill()
        process.wait()
    assert code == 0 and b"Added Nora." in shown
    assert password.encode() not in shown and key.encode() not in shown
    saved = (copy / "library-login" / "data" / "staff.json").read_text()
    assert "Nora" in saved and password not in saved


@pytest.mark.skipif(os.name == "nt", reason="Windows can't send Ctrl+C to one program")
def test_the_program_changes_no_other_folder_and_shows_no_secret(copy, monkeypatch):
    mine = copy / "library-login"
    key, password = secrets.token_hex(16), secrets.token_urlsafe(16)
    # Reached only by the right password, and then the program breaks.
    source = (mine / "server.py").read_text("utf-8")
    start = "def on_loan(database: Path) -> dict:\n"
    broken = source.replace(start, f"{start}    1 / 0\n")
    assert broken != source
    (mine / "server.py").write_text(broken, "utf-8")
    monkeypatch.setattr(staff, "DATA", mine / "data")
    monkeypatch.setattr(staff, "SCRYPT", REAL_COST)
    staff.save({"nora": make_person("Nora", password, key.encode())})
    before = files(copy)
    temporary = copy.parent / "temporary"
    temporary.mkdir()
    env = {**os.environ, staff.KEY_NAME: key, "TMPDIR": str(temporary)}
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
            found = re.fullmatch(r"Open http://(127\.0\.0\.1):(\d+) in .*\n", line)
            assert found, line + process.stderr.read()

            class Address:
                server_address = (found[1], int(found[2]))
                server_port = int(found[2])

            site = Site(Address, password, None)
            answers = [site.try_in()]
            cookie = answers[0].cookie()
            answers += [
                site.try_in(password=password + "x"),
                site.ask("/api/sign-in", "POST", password.encode(), cookie),
                site.ask("/api/loans", cookie=cookie),
            ]
            assert [answer.status for answer in answers] == [200, 401, 400, 500]
            process.send_signal(signal.SIGINT)
            out, err = process.communicate(timeout=LIMIT)
        finally:
            too_late.cancel()
            process.kill()
    assert (process.returncode, out) == (0, "The server has ended.\n")
    assert "ZeroDivisionError" in err
    number = cookie.partition("=")[2]
    said = [line + out + err] + [answer.body.decode() for answer in answers]
    said += [str(answer.headers) for answer in answers[1:]]
    for secret in (key, password, number):
        assert not any(secret in text for text in said)
    assert files(copy) == before
    assert list(temporary.iterdir()) == []


def test_only_this_computer_can_reach_the_server(site, capsys):
    assert site.server.socket.getsockname() == ("127.0.0.1", site.server.server_port)
    assert stopped(login, "--help") == 0
    options = set(re.findall(r"--\w+", capsys.readouterr().out))
    assert options == {"--help", "--port"}


def test_a_port_that_does_not_work_gets_a_clear_sentence(site, monkeypatch):
    monkeypatch.setattr(login.signal, "signal", lambda *_: None)
    port = site.server.server_port
    with pytest.raises(library.Refused, match=f"can't listen on port {port}: "):
        login.open_server(port, site.server.database, site.server.door)
    for wrong in (-1, 65536):
        text = f"Stopped: --port needs 0 to 65535, not {wrong}"
        assert stopped(login, "--port", wrong) == text


# The files


def test_only_pythons_own_modules_are_used():
    for name in ("server.py", "staff.py"):
        tree = ast.parse((FOLDER / name).read_text(encoding="utf-8"))
        used = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                used |= {each.name.partition(".")[0] for each in node.names}
            elif isinstance(node, ast.ImportFrom):
                used.add(node.module.partition(".")[0])
        assert "hashlib" in used
        assert used <= sys.stdlib_module_names


def test_git_ignores_the_secrets_and_no_file_has_one():
    listed = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "."],
        cwd=FOLDER, capture_output=True, text=True, check=True,
    ).stdout.split()  # fmt: skip
    assert {"server.py", "staff.py", ".gitignore"} <= set(listed)
    assert not [name for name in listed if name.startswith("data")]
    secret = ["data/key", "data/staff.json", "data/staff-x"]
    ignored = subprocess.run(
        ["git", "check-ignore", "--no-index", *secret],
        cwd=FOLDER, capture_output=True, text=True,
    ).stdout.split()  # fmt: skip
    assert ignored == secret
    for path in [Path(__file__), *(FOLDER / name for name in listed)]:
        for number, line in enumerate(path.read_text("utf-8").splitlines(), 1):
            assert in_text(line) is None, f"{path.name}, line {number}"


def test_the_page_shows_text_only_and_puts_no_password_in_an_address():
    script = (FOLDER / "staff.js").read_text(encoding="utf-8")
    for danger in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write",
                   "localStorage", "sessionStorage", "console."):  # fmt: skip
        assert danger not in script
    html = (FOLDER / "staff.html").read_text(encoding="utf-8")
    assert not re.search(r"<style|<script|\sstyle=|\son\w+=", html)
    assert re.findall("<form[^>]*>", html) == [
        '<form method="post" action="/api/sign-in" hidden>'
    ]
    fields = [
        dict(re.findall(r'(\w+)="([^"]*)"', tag))
        for tag in re.findall(r"<input [^>]*>", html)
    ]
    assert [(field["name"], field["autocomplete"]) for field in fields] == [
        ("name", "username"),
        ("password", "current-password"),
    ]
    assert fields[1]["type"] == "password"
    for field in fields:
        assert f'<label for="{field["id"]}">' in html
    assert '"aria-label", `Return ${loan.title}, copy ${loan.copy}`' in script


# What a reader sees


def readme():
    return (FOLDER / "README.md").read_text(encoding="utf-8")


def test_the_commands_in_the_readme_are_understood():
    commands = re.findall(r"^ *```sh\n(.*?)\n *```$", readme(), re.M | re.S)
    seen = []
    for python, path, *arguments in map(shlex.split, commands):
        program = {"server.py": login, "staff.py": staff}[Path(path).name]
        assert python == "python" and ROOT / path == FOLDER / Path(path).name
        seen.append(vars(program.make_parser().parse_args(arguments)))
    assert seen == [
        {"command": "key"},
        {"command": "add", "name": "Nora"},
        {"port": login.PORT},
        {"port": 5400},
    ]


def test_the_readme_names_the_limits_the_addresses_and_every_error():
    text = " ".join(readme().split())
    for part in (
        f"{staff.SHORTEST} to {staff.LONGEST} characters",
        f"least {staff.SHORTEST_KEY} characters",
        f"`{staff.KEY_NAME}`",
        f"ends {login.SESSION_SECONDS // 60} minutes after",
        f"After {login.MOST_TRIES} wrong tries within {login.PAUSE_SECONDS // 60} min",
        f"127.0.0.1:{login.PORT}",
        f"the day {page.LAST_DAY}",
        "encrypted connection (HTTPS)",
        "`Secure`",
        "forgotten password",
        "second step",
        "backups",
    ):
        assert part in text, part
    addresses = set(re.findall(r"^\| `(\w+ /api/\S+)` \|", readme(), re.M))
    assert addresses == {f"GET {address}" for address in login.READING} | {
        f"POST {address}" for address in login.CHANGING
    }
    table = re.findall(r"^\| (\d+) \|.*\| `(.+?)` \|$", readme(), re.M)
    # Every sentence of the server that ends with a full stop is an answer.
    sentences = {
        value
        for name, value in vars(login).items()
        if name.isupper() and isinstance(value, str) and re.fullmatch(".+\\.", value)
    }
    assert {sentence for _, sentence in table} == sentences
    assert len(table) == len(sentences) == 15


def test_the_example_is_linked_where_a_reader_looks_and_its_links_work():
    table = EXAMPLES / "README.md"
    link = "(library-login/README.md)"
    if not table.exists():
        table, link = ROOT / "README.md", "(examples/library-login/README.md)"
    assert link in table.read_text("utf-8")
    guide = (ROOT / "docs" / "using-it.md").read_text("utf-8")
    assert "(../examples/library-login)" in guide
    links = re.findall(r"\]\((?!https?:)([^)#]+)", readme())
    assert links
    for each in links:
        assert (FOLDER / each).exists(), each
    for heading in re.findall(r"\]\(#([^)]+)\)", readme()):
        titles = re.findall(r"^## (.+)$", readme(), re.M)
        assert heading in {title.lower().replace(" ", "-") for title in titles}
